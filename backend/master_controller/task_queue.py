"""
E.V.E. Task Queue System
========================
Two classes live here:

1. SmartTaskQueue  — KEPT for backward compatibility.
   The old single priority-heap queue. Still used in a few legacy paths.

2. AgentQueueManager  — NEW (replaces SmartTaskQueue as primary queue).
   One FIFO deque per agent capability ("coding", "documentation", etc.).
   Queues are created AUTOMATICALLY when a new agent type appears — zero
   code changes needed to support future agents.
   Multiple agents with the same capability share one queue (load balancing).
   Work-stealing: if an agent's primary queue is empty it can pull from
   its secondary capabilities.
"""

import heapq
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from enum import IntEnum


# =============================================================================
# SHARED PRIORITY LEVELS
# =============================================================================

class Priority(IntEnum):
    CRITICAL = 0   # Jumps to the front of its capability queue
    HIGH     = 1
    NORMAL   = 2
    LOW      = 3


# =============================================================================
# LEGACY SmartTaskQueue  (single-heap, kept for backward compatibility)
# =============================================================================

@dataclass(order=True)
class Task:
    priority:    int
    timestamp:   float    = field(compare=False)
    task_id:     str      = field(compare=False)
    task_type:   str      = field(compare=False)
    payload:     Any      = field(compare=False)
    callback:    Callable = field(compare=False, default=None)
    max_retries: int      = field(compare=False, default=3)
    retry_count: int      = field(compare=False, default=0)

    def __post_init__(self):
        if not self.task_id:
            self.task_id = str(uuid.uuid4())


class SmartTaskQueue:
    """
    LEGACY single priority-heap queue.
    Kept so existing imports/calls still work unchanged.
    New code should use AgentQueueManager.
    """

    def __init__(self, max_size: int = 1000):
        self.queue      = []
        self.max_size   = max_size
        self.lock       = threading.Lock()
        self.not_empty  = threading.Condition(self.lock)
        self.task_map   = {}
        self.processing = set()

    def enqueue(self, task_type, payload, priority=Priority.NORMAL,
                callback=None, max_retries=3):
        with self.lock:
            if len(self.queue) >= self.max_size:
                raise Exception("Queue is full")
            task = Task(
                priority=priority, timestamp=time.time(),
                task_id=str(uuid.uuid4()), task_type=task_type,
                payload=payload, callback=callback, max_retries=max_retries,
            )
            heapq.heappush(self.queue, task)
            self.task_map[task.task_id] = task
            self.not_empty.notify()
            return task.task_id

    def dequeue(self, timeout=None):
        with self.not_empty:
            while not self.queue:
                self.not_empty.wait(timeout)
                if timeout and not self.queue:
                    return None
            task = heapq.heappop(self.queue)
            self.processing.add(task.task_id)
            return task

    def mark_complete(self, task_id, success=True):
        with self.lock:
            if task_id in self.processing:
                self.processing.remove(task_id)
            if task_id in self.task_map:
                task = self.task_map[task_id]
                if not success and task.retry_count < task.max_retries:
                    task.retry_count += 1
                    task.timestamp = time.time()
                    heapq.heappush(self.queue, task)
                    return False
                del self.task_map[task_id]
                return True

    def get_queue_stats(self):
        with self.lock:
            priority_counts = {p.name: 0 for p in Priority}
            for task in self.queue:
                for p in Priority:
                    if task.priority == p:
                        priority_counts[p.name] += 1
                        break
            return {
                'total': len(self.queue), 'processing': len(self.processing),
                'by_priority': priority_counts,
                'oldest_task_age': time.time() - self.queue[0].timestamp if self.queue else 0,
            }

    def size(self):
        with self.lock:
            return len(self.queue)

    def clear(self):
        with self.lock:
            self.queue.clear()
            self.task_map.clear()
            self.processing.clear()


# =============================================================================
# AgentTask  (richer dataclass for AgentQueueManager)
# =============================================================================

@dataclass
class AgentTask:
    capability:   str
    payload:      Any
    priority:     int                = Priority.NORMAL
    task_id:      str                = field(default_factory=lambda: str(uuid.uuid4()))
    created_at:   float              = field(default_factory=time.time)
    max_retries:  int                = 3
    retry_count:  int                = 0
    callback:     Optional[Callable] = field(default=None, repr=False)
    assigned_to:  Optional[str]      = None

    @property
    def age_seconds(self):
        return time.time() - self.created_at

    @property
    def attempts_remaining(self):
        return self.max_retries - self.retry_count


# =============================================================================
# _CapabilityQueue  (one FIFO deque per agent type — internal)
# =============================================================================

class _CapabilityQueue:
    def __init__(self, capability: str, max_size: int = 500):
        self.capability = capability
        self.max_size   = max_size
        self._queue     = deque()
        self._lock      = threading.Lock()
        self._not_empty = threading.Condition(self._lock)
        self._stats     = {"enqueued": 0, "dequeued": 0, "retried": 0, "dropped": 0}

    def put(self, task: AgentTask):
        with self._not_empty:
            if len(self._queue) >= self.max_size:
                raise OverflowError(f"Queue '{self.capability}' is full ({self.max_size}).")
            if task.priority == Priority.CRITICAL:
                self._queue.appendleft(task)
            else:
                self._queue.append(task)
            self._stats["enqueued"] += 1
            self._not_empty.notify()

    def get(self, timeout=None):
        with self._not_empty:
            deadline = (time.time() + timeout) if timeout else None
            while not self._queue:
                if deadline is None:
                    self._not_empty.wait()
                else:
                    remaining = deadline - time.time()
                    if remaining <= 0:
                        return None
                    self._not_empty.wait(remaining)
            task = self._queue.popleft()
            self._stats["dequeued"] += 1
            return task

    def get_nowait(self):
        with self._lock:
            if not self._queue:
                return None
            task = self._queue.popleft()
            self._stats["dequeued"] += 1
            return task

    def requeue(self, task: AgentTask):
        with self._not_empty:
            task.retry_count += 1
            task.assigned_to  = None
            self._queue.append(task)
            self._stats["retried"] += 1
            self._not_empty.notify()

    @property
    def size(self):
        with self._lock:
            return len(self._queue)

    @property
    def is_empty(self):
        with self._lock:
            return len(self._queue) == 0

    def snapshot(self):
        with self._lock:
            return list(self._queue)

    def stats(self):
        with self._lock:
            return {"capability": self.capability, "waiting": len(self._queue), **self._stats}

    def clear(self):
        with self._lock:
            dropped = len(self._queue)
            self._queue.clear()
            self._stats["dropped"] += dropped
            return dropped


# =============================================================================
# AgentInfo  (registry entry)
# =============================================================================

@dataclass
class AgentInfo:
    agent_id:     str
    capabilities: List[str]
    status:       str            = "idle"
    current_task: Optional[str]  = None


# =============================================================================
# AgentQueueManager  (main class — use this everywhere in new code)
# =============================================================================

class AgentQueueManager:
    """
    Central per-capability FIFO queue system for all E.V.E. agents.

    • One deque per capability — auto-created on first use.
    • Multiple agents sharing a capability = automatic load balancing.
    • FIFO within each capability; CRITICAL tasks jump to the front.
    • Work-stealing: agents can pull from secondary capability queues
      when their primary is empty.
    • get_queue_stats() returns keys compatible with SmartTaskQueue so
      existing /queue/stats and /diagnostics endpoints need no changes.
    """

    def __init__(self, max_queue_size: int = 500, enable_work_stealing: bool = True):
        self._queues:        Dict[str, _CapabilityQueue] = {}
        self._agents:        Dict[str, AgentInfo]        = {}
        self._in_flight:     Dict[str, AgentTask]        = {}
        self._registry_lock  = threading.Lock()
        self._max_queue_size = max_queue_size
        self._work_stealing  = enable_work_stealing

        print("🗂️  AgentQueueManager initialized")
        print(f"   Work-stealing : {'enabled' if enable_work_stealing else 'disabled'}")
        print(f"   Max queue size: {max_queue_size} per capability")

    # ── registration ──────────────────────────────────────────────────

    def register_agent(self, agent_id: str, capabilities: List[str]):
        with self._registry_lock:
            for cap in capabilities:
                if cap not in self._queues:
                    self._queues[cap] = _CapabilityQueue(cap, self._max_queue_size)
                    print(f"   ✨ New capability queue: '{cap}'")
            self._agents[agent_id] = AgentInfo(agent_id=agent_id, capabilities=capabilities)
            print(f"   ✅ Registered: {agent_id}  →  {capabilities}")

    def unregister_agent(self, agent_id: str):
        with self._registry_lock:
            if agent_id in self._agents:
                self._agents[agent_id].status = "offline"
                print(f"   📴 Agent offline: {agent_id}")

    def update_agent_status(self, agent_id: str, status: str):
        if agent_id in self._agents:
            self._agents[agent_id].status = status

    # ── enqueue ───────────────────────────────────────────────────────

    def enqueue(self, capability: str, payload: Any,
                priority: int = Priority.NORMAL, max_retries: int = 3,
                callback=None, task_id: str = None) -> str:
        with self._registry_lock:
            if capability not in self._queues:
                self._queues[capability] = _CapabilityQueue(capability, self._max_queue_size)
                print(f"   ⚡ Auto-created queue: '{capability}'")

        task = AgentTask(capability=capability, payload=payload, priority=priority,
                         task_id=task_id or str(uuid.uuid4()),
                         max_retries=max_retries, callback=callback)
        self._queues[capability].put(task)
        print(f"   📥 Enqueued [{capability}] {task.task_id[:8]}… "
              f"(priority={priority}, queue_size={self._queues[capability].size})")
        return task.task_id

    # ── dequeue ───────────────────────────────────────────────────────

    def dequeue(self, agent_id: str, timeout: float = 5.0) -> Optional[AgentTask]:
        if agent_id not in self._agents:
            raise KeyError(f"Unknown agent '{agent_id}'. Call register_agent() first.")

        agent = self._agents[agent_id]
        caps  = agent.capabilities

        for i, cap in enumerate(caps):
            queue = self._queues.get(cap)
            if queue is None:
                continue
            is_last = (i == len(caps) - 1)
            task = queue.get_nowait() if (self._work_stealing and not is_last) else queue.get(timeout=timeout)

            if task is not None:
                task.assigned_to             = agent_id
                self._in_flight[task.task_id] = task
                agent.status                 = "busy"
                agent.current_task           = task.task_id
                stolen = f" (stolen from '{cap}')" if cap != caps[0] else ""
                print(f"   📤 {agent_id} dequeued [{cap}] {task.task_id[:8]}…{stolen}")
                return task

        return None

    # ── complete ──────────────────────────────────────────────────────

    def complete(self, task_id: str, agent_id: str, success: bool = True) -> bool:
        task = self._in_flight.pop(task_id, None)
        if task is None:
            print(f"   ⚠️  complete() unknown task {task_id[:8]}…")
            return True

        if agent_id in self._agents:
            self._agents[agent_id].status       = "idle"
            self._agents[agent_id].current_task = None

        if success:
            print(f"   ✅ {task_id[:8]}… completed by {agent_id}")
            if task.callback:
                try:
                    task.callback(task, success=True)
                except Exception as e:
                    print(f"   ⚠️  Callback error: {e}")
            return True

        if task.attempts_remaining > 0:
            print(f"   🔁 {task_id[:8]}… failed — requeueing "
                  f"({task.retry_count + 1}/{task.max_retries})")
            q = self._queues.get(task.capability)
            if q:
                q.requeue(task)
            return False

        print(f"   ❌ {task_id[:8]}… DROPPED after {task.max_retries} retries")
        if task.callback:
            try:
                task.callback(task, success=False)
            except Exception as e:
                print(f"   ⚠️  Callback error: {e}")
        return True

    # ── stats ─────────────────────────────────────────────────────────

    def get_queue_stats(self) -> dict:
        """Keys are backward-compatible with SmartTaskQueue.get_queue_stats()."""
        per_cap       = {}
        total_waiting = 0
        for cap, q in self._queues.items():
            s = q.stats()
            per_cap[cap] = s
            total_waiting += s["waiting"]

        agent_summary = {
            aid: {"capabilities": info.capabilities, "status": info.status,
                  "current_task": (info.current_task[:8] + "…") if info.current_task else None}
            for aid, info in self._agents.items()
        }

        return {
            # backward-compat keys
            "total":            total_waiting,
            "processing":       len(self._in_flight),
            "by_priority":      {},
            "oldest_task_age":  self._oldest_task_age(),
            # new richer keys
            "total_waiting":    total_waiting,
            "total_in_flight":  len(self._in_flight),
            "capability_queues": per_cap,
            "agents":           agent_summary,
            "registered_capabilities": list(self._queues.keys()),
        }

    def _oldest_task_age(self) -> float:
        oldest = 0.0
        for q in self._queues.values():
            snap = q.snapshot()
            if snap:
                age = snap[0].age_seconds
                if age > oldest:
                    oldest = age
        return oldest

    def queue_sizes(self) -> Dict[str, int]:
        return {cap: q.size for cap, q in self._queues.items()}

    def get_waiting_tasks(self, capability: str = None) -> list:
        if capability:
            q = self._queues.get(capability)
            return q.snapshot() if q else []
        result = []
        for q in self._queues.values():
            result.extend(q.snapshot())
        return result

    def clear_queue(self, capability: str) -> int:
        q = self._queues.get(capability)
        if not q:
            return 0
        dropped = q.clear()
        print(f"   🧹 Cleared {dropped} tasks from '{capability}'")
        return dropped

    def clear_all(self):
        for cap in list(self._queues.keys()):
            self.clear_queue(cap)

    def print_status(self):
        print("\n" + "=" * 60)
        print("📊 E.V.E. AGENT QUEUE STATUS")
        print("=" * 60)
        print(f"\n{'CAPABILITY QUEUES':─<40}")
        for cap, q in self._queues.items():
            s   = q.stats()
            bar = "█" * min(s["waiting"], 20)
            print(f"  {cap:<22} waiting={s['waiting']:>3}  {bar}")
        print(f"\n{'AGENTS':─<40}")
        for aid, info in self._agents.items():
            icon     = "🟢" if info.status == "idle" else ("🔴" if info.status == "busy" else "⚫")
            task_str = f"→ {info.current_task[:8]}…" if info.current_task else ""
            print(f"  {icon} {aid:<28} {info.status:<8} {task_str}")
        print(f"\n  In-flight: {len(self._in_flight)}")
        print("=" * 60 + "\n")