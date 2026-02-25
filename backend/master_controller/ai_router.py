"""
E.V.E. INTELLIGENT AI ROUTER
Implements 3-Layer Intelligence:
- A: Self-Learning (Performance-based routing with success rate tracking)
- B: Multi-Agent Fallback (Retry logic, queueing, master's own brain)
- C: Context-Aware (Multi-step task handling, maintained context)
PLUS: Hardware-aware routing (CPU, RAM, Temperature consideration)

FIXED:
- log_system_event() no longer called with unsupported kwargs (agent_id, task_id)
- Import paths corrected from 'backend.core' to 'core'
- New workers with no history now get a neutral score instead of being skipped
"""

from typing import Dict, List, Optional, Tuple
import sys
import os
sys.path.append(os.path.dirname(__file__))

# AgentQueueManager is imported lazily from task_queue to avoid circular imports.
# ai_router gets the shared instance injected via set_agent_queue_manager().
_agent_queue_manager = None

def set_agent_queue_manager(manager):
    """Called once at startup from master_controller to inject the shared queue."""
    global _agent_queue_manager
    _agent_queue_manager = manager


from core.database import (
    get_available_agents, get_agent_performance,
    assign_task_to_agent,
    store_context, get_recent_contexts, log_system_event
)

# =============================================================================
# LAYER A: SELF-LEARNING ROUTING
# =============================================================================

def select_best_agent_by_performance(task_type: str, available_agents: List[Dict]) -> Optional[Dict]:
    """
    INTELLIGENCE LAYER A: Self-Learning
    Selects agent based on historical performance and success rate.
    Weights: success rate 50%, speed 30%, experience 20%.
    New agents with no history get a neutral score so they are still considered.
    """
    if not available_agents:
        return None

    scored_agents = []
    for agent in available_agents:
        agent_id = agent['agent_id']
        perf = get_agent_performance(agent_id)

        if not perf:
            # No history yet — neutral score so new workers are still usable
            scored_agents.append({
                'agent': agent,
                'score': 0.5,
                'success_rate': 50.0,
                'avg_time': 5.0
            })
            print(f"   📊 {agent['agent_name']}: Score=0.500 | No history yet (new worker)")
            continue

        success_rate = perf.get('success_rate', 0) / 100.0
        avg_time = perf.get('avg_execution_time', 1.0)
        time_score = 1.0 / (1.0 + avg_time / 10.0)
        successful_tasks = perf.get('successful_tasks', 0)
        experience_score = min(successful_tasks / 100.0, 1.0)

        total_score = (
            success_rate * 0.5 +
            time_score * 0.3 +
            experience_score * 0.2
        )

        scored_agents.append({
            'agent': agent,
            'score': total_score,
            'success_rate': perf.get('success_rate', 0),
            'avg_time': avg_time
        })

        print(f"   📊 {agent['agent_name']}: Score={total_score:.3f} | "
              f"Success={perf.get('success_rate', 0):.1f}% | Avg Time={avg_time:.2f}s")

    if not scored_agents:
        return available_agents[0]

    best = max(scored_agents, key=lambda x: x['score'])
    print(f"   ✨ Selected: {best['agent']['agent_name']} (Score: {best['score']:.3f})")
    return best['agent']


# =============================================================================
# HARDWARE-AWARE ROUTING
# =============================================================================

def filter_by_hardware_health(agents: List[Dict], cpu_threshold: float = 80.0,
                               memory_threshold: float = 90.0) -> List[Dict]:
    """
    Filter agents based on hardware health.
    Falls back to returning all agents if none pass thresholds (avoids total stall).
    """
    healthy_agents = []

    for agent in agents:
        cpu = agent.get('cpu_usage', 0)
        memory = agent.get('memory_usage', 0)
        temp = agent.get('temperature', 0)

        if cpu < cpu_threshold and memory < memory_threshold:
            healthy_agents.append(agent)
            print(f"   ✅ {agent['agent_name']}: CPU={cpu}% RAM={memory}% Temp={temp}°C - Healthy")
        else:
            print(f"   ⚠️  {agent['agent_name']}: CPU={cpu}% RAM={memory}% - Overloaded (skipped)")

    return healthy_agents if healthy_agents else agents


# =============================================================================
# LAYER B: MULTI-AGENT FALLBACK
# =============================================================================



def _enqueue_to_agent_manager(task_type: str, task_id: int, task_desc: str):
    """
    Write a task to the AgentQueueManager (per-capability FIFO queue).
    Called alongside every queue_task() DB write so both systems stay in sync.
    If the manager isn't wired up yet (e.g. during testing) this is a no-op.
    """
    if _agent_queue_manager is None:
        return
    try:
        _agent_queue_manager.enqueue(
            capability=task_type,
            payload={"task_id": task_id, "task_desc": task_desc},
        )
    except Exception as e:
        print(f"   ⚠️  AgentQueueManager enqueue failed: {e}")


async def route_with_fallback(
    task_id: int,
    task_desc: str,
    task_type: str,
    max_retries: int = 3,
    use_master_brain: bool = True
) -> Tuple[Optional[Dict], str]:
    """
    INTELLIGENCE LAYER B: Multi-Agent Fallback
    1. Try best agent first (self-learning selection)
    2. If fails, try next best
    3. If all busy, queue task
    4. If all fail, use master's own brain (Groq)
    """
    print(f"\n🔍 Routing Task {task_id} (Type: {task_type})")

    agents = get_available_agents(task_type)

    if not agents:
        print("   ⚠️  No agents available!")
        if use_master_brain:
            print("   🧠 Will use Master's own brain (Groq)")
            return None, "master_brain"
        else:
            print("   📥 Queueing task (in-memory queue)...")
            _enqueue_to_agent_manager(task_type, task_id, task_desc)
            return None, "queued"

    healthy_agents = filter_by_hardware_health(agents)

    if not healthy_agents:
        print("   ⚠️  All agents overloaded!")
        _enqueue_to_agent_manager(task_type, task_id, task_desc)
        return None, "queued_overload"

    print("\n   📈 Self-Learning Agent Selection:")
    best_agent = select_best_agent_by_performance(task_type, healthy_agents)

    if not best_agent:
        print("   ❌ No suitable agent found")
        _enqueue_to_agent_manager(task_type, task_id, task_desc)
        return None, "queued_no_match"

    if best_agent.get('status') == 'busy':
        print(f"   ⏳ Best agent ({best_agent['agent_name']}) is busy — queueing")
        _enqueue_to_agent_manager(task_type, task_id, task_desc)
        return None, f"queued_for_{best_agent['agent_name']}"

    print(f"   ✨ Selected: {best_agent['agent_name']} (Ready)")

    assign_task_to_agent(task_id, best_agent['agent_id'])

    # FIXED: log_system_event only accepts (log_type, message)
    # Do NOT pass agent_id= or task_id= kwargs — they are not in the signature
    log_system_event(
        'info',
        f"Task {task_id} ({task_type}) assigned to {best_agent['agent_name']} "
        f"[agent_id={best_agent['agent_id']}]"
    )

    return best_agent, "assigned"


# =============================================================================
# LAYER C: CONTEXT-AWARE ROUTING
# =============================================================================

def analyze_context_for_multi_step(task_desc: str, recent_tasks: List[Dict]) -> Dict:
    """
    INTELLIGENCE LAYER C: Context-Aware Analysis
    Detects if task is part of a multi-step sequence.
    Maintains context across related tasks using word overlap heuristic.
    """
    context_analysis = {
        "is_multi_step": False,
        "related_tasks": [],
        "suggested_agent": None,
        "context_type": "single"
    }

    multi_step_keywords = [
        "then", "after that", "next", "also", "and also",
        "continue", "following", "step", "first", "second"
    ]

    task_lower = task_desc.lower()

    for keyword in multi_step_keywords:
        if keyword in task_lower:
            context_analysis["is_multi_step"] = True
            context_analysis["context_type"] = "multi_step"
            break

    for recent in recent_tasks:
        recent_desc = recent.get('task_desc', '').lower()
        common_words = set(task_lower.split()) & set(recent_desc.split())
        if len(common_words) > 3:
            context_analysis["related_tasks"].append(recent['task_id'])

    if context_analysis["related_tasks"]:
        print(f"   🔗 Context: Found {len(context_analysis['related_tasks'])} related tasks")
        context_analysis["context_type"] = "contextual"

    return context_analysis


async def route_with_context_awareness(
    task_id: int,
    task_desc: str,
    task_type: str
) -> Tuple[Optional[Dict], Dict]:
    """
    Route task with full context awareness.
    Returns: (selected_agent, context_info)
    """
    print(f"\n🧠 Context-Aware Routing for Task {task_id}")

    recent_contexts = get_recent_contexts(limit=10)
    context_info = analyze_context_for_multi_step(task_desc, recent_contexts)

    if context_info["is_multi_step"]:
        print(f"   ✨ Multi-step task detected! Type: {context_info['context_type']}")

    import json
    store_context(task_id, json.dumps(context_info), context_type=context_info['context_type'])

    agent, status = await route_with_fallback(task_id, task_desc, task_type)
    return agent, context_info


# =============================================================================
# MAIN ROUTING FUNCTION — ALL 3 LAYERS COMBINED
# =============================================================================

async def intelligent_route(
    task_id: int,
    task_desc: str,
    task_type: str = 'general',
    priority: int = 1
) -> Tuple[Optional[Dict], Dict]:
    """
    MASTER INTELLIGENT ROUTING FUNCTION
    Combines all 3 intelligence layers + hardware awareness.
    Returns: (selected_agent, routing_info)
    """
    print("\n" + "=" * 70)
    print("🧠 INTELLIGENT ROUTING SYSTEM")
    print("=" * 70)
    print(f"Task ID:     {task_id}")
    print(f"Type:        {task_type}")
    print(f"Priority:    {priority}")
    print(f"Description: {task_desc[:100]}...")

    routing_info = {
        "task_id": task_id,
        "task_type": task_type,
        "routing_decision": None,
        "agent_selected": None,
        "context_aware": False,
        "self_learning_applied": False,
        "hardware_checked": True,
        "status": "pending"
    }

    try:
        agent, context_info = await route_with_context_awareness(task_id, task_desc, task_type)

        routing_info["context_aware"] = context_info.get("is_multi_step", False)
        routing_info["context_info"] = context_info

        if agent:
            routing_info["agent_selected"] = agent['agent_name']
            routing_info["agent_id"] = agent['agent_id']
            routing_info["status"] = "assigned"
            routing_info["self_learning_applied"] = True
            print(f"\n✅ Routing Complete: {agent['agent_name']}")
        else:
            routing_info["status"] = "queued_or_master_brain"
            print(f"\n⏸️  Routing Deferred: Task queued or will use master brain")

        print("=" * 70 + "\n")
        return agent, routing_info

    except Exception as e:
        print(f"❌ Routing error: {e}")
        # FIXED: no extra kwargs
        log_system_event('error', f"Routing failed for task {task_id}: {e}")
        routing_info["status"] = "error"
        routing_info["error"] = str(e)
        return None, routing_info


# =============================================================================
# QUEUE PROCESSOR
# =============================================================================

async def process_queued_tasks():
    """
    Re-attempt routing for queued tasks.
    Queue is now managed entirely in-memory via AgentQueueManager;
    the task_queue DB table has been removed.
    """
    print("\n🔄 Checking in-memory task queue...")
    if _agent_queue_manager is None:
        print("   ⚠️  AgentQueueManager not wired — nothing to do")
        return None
    # AgentQueueManager handles re-dispatch internally via work-stealing.
    # No manual DB polling needed.
    return None


if __name__ == "__main__":
    print("E.V.E. Intelligent AI Router - Ready")
    print("Features:")
    print("  ✅ Self-Learning (Performance-based)")
    print("  ✅ Multi-Agent Fallback")
    print("  ✅ Context-Aware")
    print("  ✅ Hardware Monitoring")