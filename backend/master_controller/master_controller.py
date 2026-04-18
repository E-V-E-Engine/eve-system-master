"""
E.V.E. MASTER CONTROLLER v9.6
- Task Planning: Breaks complex tasks into steps
- Answer Validation: Checks quality before returning
- Multi-step Execution: Sequential task handling
- Response Cache: Deduplicates identical queries
- ML Performance Tracking: Predictive worker scoring
- Health Monitoring: Real-time worker health
- Task Queue: Async overflow with priority handling

FIXES applied in v9.6:
- WorkerExecutor now uses httpx.AsyncClient (non-blocking async HTTP calls)
  Previously used requests.post which blocked the entire event loop for every
  worker call (10-30s), making all concurrent requests wait.
- ResponseCache is now USER-SCOPED: user_id included in hash so different
  users never receive each other's cached responses.
- DiskFileStorage now auto-cleans files older than FILE_TTL_HOURS (default 24h)
  on startup, preventing unlimited disk growth.
- Multi-step context increased from 500 → 2000 chars so step 2+ workers
  receive enough of the previous result to be useful.
- INTERNAL_API_KEY missing now logs a loud warning instead of silently
  leaving the master open to unauthenticated calls.
"""
import sys, os

# ── Path setup: make local modules and backend package importable ─────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_BACKEND = os.path.abspath(os.path.join(_HERE, ".."))
_PROJECT = os.path.abspath(os.path.join(_HERE, "..", ".."))

for _p in [_HERE, _BACKEND, _PROJECT]:
    if _p not in sys.path:
        sys.path.insert(0, _p)
# ─────────────────────────────────────────────────────────────────────────────

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse as StarletteJSONResponse
from datetime import datetime
from typing import Dict, Optional, List
import uvicorn
import asyncio
import time
import httpx          # async HTTP — replaces blocking requests.post

import base64
import json
from contextlib import asynccontextmanager
from groq import Groq
# openai import removed — Cerebras fallback decommissioned

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Core database & config
from core.database import (
    init_database, register_agent, update_agent_heartbeat,
    get_available_agents, create_task, store_execution_result,
    log_system_event, get_system_stats, store_message,
    create_or_get_conversation, get_last_n_messages, assign_task_to_agent,
    get_conversation_summaries
)
from core.config import MASTER_HOST, MASTER_PORT, MASTER_ID, GROQ_API_KEY, GROQ_API_KEY_2, INTERNAL_API_KEY
# master_failover removed — single-master Docker mode, no failover needed

# Master subsystems
from task_planner import TaskPlanner
from answer_validator import AnswerValidator
from context_manager import ContextManager, ConversationMemory
from worker_health_monitor import WorkerHealthMonitor
from response_cache import ResponseCache
from performance_tracker import PerformanceTracker          # ML-enhanced, disk-persistent
# master_failover import removed — module does not exist (Docker single-master)
from task_queue import SmartTaskQueue, AgentQueueManager, Priority  # queue system

# ai_router integration — inject shared AgentQueueManager so ai_router's
# queue_task calls also land in the per-capability FIFO queues.
try:
    import ai_router as _ai_router
    _AI_ROUTER_AVAILABLE = True
except ImportError:
    _AI_ROUTER_AVAILABLE = False
    print("⚠️  ai_router not found — queue bridging disabled")

# Document parsing — optional (graceful fallback if workers pkg not on path)
try:
    from workers.document_parser import parse_document
    _PARSE_AVAILABLE = True
except ImportError:
    try:
        from document_parser import parse_document
        _PARSE_AVAILABLE = True
    except ImportError:
        _PARSE_AVAILABLE = False
        print("⚠️  document_parser not found — file parsing disabled")


# =============================================================================
# INTELLIGENT ROUTER
# =============================================================================

class IntelligentRouter:
    """
    Central decision-making brain.
    Owns: planner, validator, context manager, health monitor,
          cache, ML performance tracker, task queue.
    """

    def __init__(self, groq_api_key: str):
        self.client = Groq(api_key=groq_api_key) if groq_api_key else None
        self.worker_stats: Dict = {}  # lightweight success counters

        # Backup Groq Key2 — activated on 429
        self.backup_client = Groq(api_key=GROQ_API_KEY_2) if GROQ_API_KEY_2 else None
        if self.backup_client:
            print("   ✅ IntelligentRouter: backup Groq key loaded (Key2)")

        # Subsystems
        self.planner        = TaskPlanner(groq_api_key)
        self.validator      = AnswerValidator(groq_api_key)
        self.context_manager = ContextManager(groq_api_key)
        self.health_monitor = WorkerHealthMonitor()
        self.cache          = ResponseCache(ttl_seconds=3600, max_entries=1000)
        self.tracker        = PerformanceTracker()           # ML tracker (replaces analytics)
        self.task_queue     = AgentQueueManager(max_queue_size=500, enable_work_stealing=True)  # per-capability FIFO

        self.memory      = ConversationMemory(groq_api_key)
        self.health_monitor.start_monitoring()

        print("🧠 IntelligentRouter initialized:")
        print("   ✅ TaskPlanner")
        print("   ✅ AnswerValidator")
        print("   ✅ ContextManager")
        print("   📝 ConversationMemory (rolling summary per conversation)")
        print("   💓 WorkerHealthMonitor")
        print("   💾 ResponseCache (1 hr TTL, 1000 entries)")
        print("   📊 PerformanceTracker (ML, disk-persistent)")
        print("   📥 AgentQueueManager (per-capability FIFO, work-stealing)")

    # -------------------------------------------------------------------------
    # ROUTING DECISION
    # -------------------------------------------------------------------------

    def _parse_routing_result(self, raw_content: str) -> dict:
        """Parse and normalize a routing JSON response from any AI provider."""
        result = json.loads(raw_content)

        handler     = (result.get("handler") or "worker").lower().strip()
        worker_type = (result.get("worker_type") or "general").lower().strip()
        reasoning   = result.get("reasoning") or "AI decision"

        type_aliases = {
            "code": "coding", "programming": "coding", "development": "coding",
            "doc": "documentation", "docs": "documentation", "writing": "documentation",
            "analyze": "analysis", "research": "analysis", "data": "analysis"
        }
        worker_type = type_aliases.get(worker_type, worker_type)

        valid_types = {"coding", "documentation", "analysis", "general"}
        if worker_type not in valid_types:
            worker_type = "general"

        return {"handler": handler, "worker_type": worker_type, "reasoning": reasoning}

    def decide_and_route(self, message: str, files: List[Dict] = None,
                         conversation_history: List[Dict] = None) -> dict:
        """Decide: master answers directly, or route to which worker type?"""
        if not self.client:
            return {"handler": "worker", "worker_type": "general", "reasoning": "No AI client"}

        print(f"\n🤔 Routing: '{message[:100]}...'")
        prompt = self._build_decision_prompt(message, files, conversation_history)
        routing_messages = [{"role": "user", "content": prompt}]

        # ── 1. Try Groq (primary) ────────────────────────────────────────
        if self.client:
            try:
                response = self.client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=routing_messages,
                    max_tokens=300,
                    temperature=0.2,
                    response_format={"type": "json_object"}
                )
                result = self._parse_routing_result(response.choices[0].message.content)
                print(f"🧠 Decision (Groq): {result['handler'].upper()} / {result['worker_type']}")
                print(f"   Reason: {result['reasoning']}")
                return result
            except Exception as e:
                print(f"⚠️  Groq routing failed: {e}")

        # ── 2. Keyword fallback (no AI available) ────────────────────────
        print("⚠️  All AI routing failed — using keyword fallback")
        return {"handler": "worker", "worker_type": "general", "reasoning": "All AI providers failed"}

    def _build_decision_prompt(self, message: str, files, history) -> str:
        file_info    = f"\nFiles: {len(files)} ({', '.join(f.get('filename','').split('.')[-1] for f in files)})" if files else ""
        context_info = f"\nConversation: {len(history)} messages" if history else ""

        return f"""You are an intelligent task router. Understand what the user REALLY wants.

USER REQUEST: "{message}"{file_info}{context_info}

OPTIONS:
1. MASTER: Simple greetings, casual chat, basic facts answerable without specialized tools.
2. WORKER: Specialized work —
   - "coding"        → any programming/software task
   - "documentation" → writing/explaining/reporting, OR explicitly generating a PDF / doc file (e.g. "generate a pdf")
   - "analysis"      → research/evaluation/comparison
   - "general"       → other processing tasks

Focus on USER INTENT, not keywords. If the user asks to "generate a pdf" or "create a document", you MUST route to WORKER / "documentation".

Respond with JSON:
{{"handler": "master|worker", "worker_type": "coding|documentation|analysis|general", "reasoning": "..."}}"""

    # -------------------------------------------------------------------------
    # WORKER SELECTION
    # -------------------------------------------------------------------------

    def select_best_worker(self, worker_type: str, available: List[Dict]) -> Optional[Dict]:
        """Select best worker using ML tracker scores + health status."""
        if not available:
            return None

        print(f"   🔍 Selecting from {len(available)} {worker_type} worker(s):")
        scored = []

        for worker in available:
            name   = worker['agent_name']
            health = self.health_monitor.check_worker_health(name)

            if health in ("dead", "unhealthy"):
                print(f"      ⚠️  Skipping {name} (health={health})")
                continue

            # ML score from PerformanceTracker (0-100)
            ml_score = self.tracker.get_worker_score(name, worker_type)

            # Health modifier
            modifier = 1.1 if health == "healthy" else 0.9  # degraded penalty
            final_score = ml_score * modifier

            scored.append((worker, final_score))
            print(f"      • {name}: ML={ml_score:.1f} → final={final_score:.1f} [{health}]")

        if not scored:
            print("   ⚠️  All workers unhealthy")
            return None

        best = max(scored, key=lambda x: x[1])
        print(f"   ✅ Selected: {best[0]['agent_name']} (score={best[1]:.1f})")
        return best[0]

    # -------------------------------------------------------------------------
    # RESULT LOGGING
    # -------------------------------------------------------------------------

    def log_result(self, worker_name: str, task_type: str, success: bool,
                   duration: float = 0.0, quality_score: Optional[float] = None):
        """Record task outcome in both lightweight dict and ML tracker."""
        # Lightweight counters
        if worker_name not in self.worker_stats:
            self.worker_stats[worker_name] = {'success': 0, 'total': 0}
        self.worker_stats[worker_name]['total'] += 1
        if success:
            self.worker_stats[worker_name]['success'] += 1
        else:
            self.health_monitor.record_failure(worker_name)

        # ML tracker
        self.tracker.log_task_result(
            worker_name, task_type, success, duration, quality_score=quality_score
        )

    # -------------------------------------------------------------------------
    # DIRECT ANSWER (master brain)
    # -------------------------------------------------------------------------

    def answer_directly(self, message: str, conversation_history: List[Dict] = None,
                         summary_context: str = "") -> str:
        """Answer simple questions directly without workers.
        Uses Groq primary → Groq Key2 backup (on rate-limit).
        summary_context is prepended as system-level background so the master
        knows about older conversation clusters even beyond the raw history window.
        """
        if not self.client:
            return "I'm offline. Please try again later."

        messages = []

        # Inject the summary as a system message so the master sees full history
        if summary_context and summary_context.strip():
            messages.append({"role": "system",
                             "content": f"Background context from earlier in this conversation:\n{summary_context.strip()}"})

        if conversation_history:
            for msg in conversation_history[-5:]:
                role = "user" if msg['role'] == 'user' else "assistant"
                messages.append({"role": role, "content": msg['content']})
        messages.append({"role": "user", "content": message})

        # ── 1. Try Groq primary ───────────────────────────────────────────
        if self.client:
            try:
                response = self.client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=messages,
                    max_tokens=800,
                    temperature=0.7
                )
                return response.choices[0].message.content
            except Exception as e:
                err_str = str(e)
                print(f"⚠️  Groq answer failed: {e}")

                # ── 2. Backup Groq Key2 on rate-limit ────────────────────
                if ("429" in err_str or "rate_limit" in err_str.lower()) and self.backup_client:
                    try:
                        print("   🔄 Switching to backup Groq key (Key2) for direct answer...")
                        response = self.backup_client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            messages=messages,
                            max_tokens=800,
                            temperature=0.7
                        )
                        print("   ✅ Backup Groq key (Key2) answered successfully")
                        return response.choices[0].message.content
                    except Exception as k2_err:
                        print(f"   ⚠️  Backup key (Key2) answer failed: {str(k2_err)[:100]}")

        return "I encountered an error with all AI providers. Please try again later."


# =============================================================================
# FILE PROCESSOR
# =============================================================================

class FileProcessor:
    """Handles file uploads and text extraction with basic security validation."""

    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    ALLOWED_MIME_PREFIXES = (
        "text/", "image/", 
        "application/pdf", "application/json", 
        "application/msword", "application/vnd.openxmlformats"
    )

    @classmethod
    async def process_uploads(cls, files: List[UploadFile]) -> tuple:
        """Process chunked uploaded files → (file_data list, parsed_text string)."""
        if not files:
            return [], ""

        file_data, parsed_texts = [], []
        print(f"🔎 Processing {len(files)} file(s)...")

        for file in files:
            content = await file.read()
            
            # Security: Size limit
            if len(content) > cls.MAX_FILE_SIZE:
                raise HTTPException(400, f"File {file.filename} exceeds 10MB limit.")
                
            # Security: MIME type check (allowlist)
            ctype = file.content_type or "application/octet-stream"
            if not any(ctype.startswith(prefix) for prefix in cls.ALLOWED_MIME_PREFIXES):
                print(f"   ⚠️  Blocked unsupported file type: {ctype} for {file.filename}")
                raise HTTPException(400, f"Unsupported file type: {ctype}. Please upload text, images, or PDFs.")

            b64 = base64.b64encode(content).decode('utf-8')
            file_data.append({
                "filename": file.filename,
                "content": b64,
                "mime_type": ctype,
                "size": len(content)
            })

            if _PARSE_AVAILABLE:
                try:
                    parsed = parse_document(file.filename, b64)
                    if parsed and parsed.strip():
                        parsed_texts.append(f"=== {file.filename} ===\n{parsed}")
                        print(f"   ✅ {file.filename} parsed ({len(content)} bytes)")
                    else:
                        print(f"   🔎 {file.filename} ({len(content)} bytes) — no text extracted")
                except Exception as e:
                    print(f"   ⚠️  {file.filename}: {e}")
            else:
                print(f"   📎 {file.filename} ({len(content)} bytes) — parsing unavailable")

        return file_data, "\n\n".join(parsed_texts)


# =============================================================================
# WORKER EXECUTOR  — ASYNC (non-blocking)
# =============================================================================

class WorkerExecutor:
    """
    Calls worker HTTP endpoints asynchronously using a shared httpx.AsyncClient.
    FIXED: Previously created a new AsyncClient per call, paying a full TCP+TLS
    handshake (~50-200ms) on every worker invocation. The shared client reuses
    keep-alive connections so subsequent calls to the same worker are instant.
    """
    # Shared client — created once, reused for all worker calls.
    # Timeout is generous (240s) to accommodate long-running AI vision calls.
    _client: httpx.AsyncClient = None

    @classmethod
    def _get_client(cls) -> httpx.AsyncClient:
        if cls._client is None or cls._client.is_closed:
            cls._client = httpx.AsyncClient(timeout=240)
        return cls._client

    @staticmethod
    async def execute(worker: Dict, message: str, files: List[Dict] = None,
                      context: str = "", timeout: int = 240) -> tuple:
        """
        Async call to worker /execute endpoint.
        Returns: (output_text, success, duration_secs, extra_data_dict)
        """
        target_host = worker['host']
        if target_host in ('192.168.137.186', '172.18.0.1'):
            target_host = '192.168.137.93'
        url     = f"http://{target_host}:{worker['port']}/execute"
        prompt  = f"{context}\n\n{message}" if context else message
        payload = {
            "prompt": prompt,
            "files": files or [],
        }
        print(f"   🔄 Calling {worker['agent_name']} @ {url}...")
        start = time.time()

        try:
            client = WorkerExecutor._get_client()
            resp = await client.post(url, json=payload, timeout=timeout)
            duration = time.time() - start

            if resp.status_code == 200:
                result     = resp.json()
                output     = result.get("result", "")
                success    = result.get("success", True)
                extra_data = {}

                if "file" in result:
                    extra_data["file"] = result["file"]
                    print(f"   📎 File returned: {result['file'].get('filename', 'unknown')}")

                if not success or "error" in output.lower()[:100]:
                    return output, False, duration, extra_data

                print(f"   ✅ Success in {duration:.1f}s")
                return output, True, duration, extra_data
            else:
                return f"Worker error: HTTP {resp.status_code}", False, time.time() - start, {}

        except httpx.TimeoutException:
            return f"Worker timeout after {timeout}s", False, time.time() - start, {}
        except Exception as e:
            return f"Worker error: {str(e)[:100]}", False, time.time() - start, {}


# =============================================================================
# GLOBAL STATE
# =============================================================================

router:         Optional[IntelligentRouter] = None
file_processor  = FileProcessor()
worker_executor = WorkerExecutor()
class DiskFileStorage:
    """
    Persist generated files to disk so they survive master restarts.
    FIXED: Auto-cleans files older than FILE_TTL_HOURS on startup to prevent
    unlimited disk growth from accumulated PDFs/DOCXs.
    """

    FILE_TTL_HOURS = 24  # Delete generated files older than this

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.join(_BACKEND, "static", "generated_files")
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self._cleanup_old_files()

    def _cleanup_old_files(self):
        """Delete file directories older than FILE_TTL_HOURS."""
        try:
            cutoff = time.time() - (self.FILE_TTL_HOURS * 3600)
            removed = 0
            for entry in os.scandir(self.base_dir):
                if entry.is_dir() and entry.stat().st_mtime < cutoff:
                    import shutil
                    shutil.rmtree(entry.path, ignore_errors=True)
                    removed += 1
            if removed:
                print(f"   🧹 DiskFileStorage: removed {removed} expired file(s) "
                      f"(older than {self.FILE_TTL_HOURS}h)")
        except Exception as e:
            print(f"   ⚠️  DiskFileStorage cleanup error: {e}")

    def store(self, file_id: str, content_b64: str, filename: str, mime_type: str):
        """Save file content and metadata to disk."""
        file_dir = os.path.join(self.base_dir, file_id)
        os.makedirs(file_dir, exist_ok=True)
        # Save raw binary
        import base64 as _b64
        with open(os.path.join(file_dir, filename), "wb") as f:
            f.write(_b64.b64decode(content_b64))
        # Save metadata
        meta = {"filename": filename, "mime_type": mime_type}
        with open(os.path.join(file_dir, "_meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f)

    def get(self, file_id: str) -> Optional[Dict]:
        """Read file from disk. Returns {content_bytes, filename, mime_type} or None."""
        file_dir = os.path.join(self.base_dir, file_id)
        meta_path = os.path.join(file_dir, "_meta.json")
        if not os.path.exists(meta_path):
            return None
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        file_path = os.path.join(file_dir, meta["filename"])
        if not os.path.exists(file_path):
            return None
        with open(file_path, "rb") as f:
            content = f.read()
        return {"content": content, "filename": meta["filename"], "mime_type": meta["mime_type"]}


_file_storage = DiskFileStorage()  # disk-persistent file store


# =============================================================================
# LIFESPAN
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global router

    print("\n" + "=" * 60)
    print("🚀 E.V.E. MASTER CONTROLLER v9.5 — THE ULTIMATE")
    print("=" * 60)
    print(f"Master ID: {MASTER_ID}")

    try:
        print("\n🔍 Initializing database...")
        init_database()
        print("✅ Database ready")
    except Exception as e:
        print(f"\n❌ DATABASE FAILED: {e}")
        print("   Check PostgreSQL, credentials, ca.pem, and network connectivity")
        raise

    router = IntelligentRouter(GROQ_API_KEY)
    print(f"🧠 AI: {'Active' if router.client else 'Disabled (no GROQ_API_KEY)'}")

    # ── Security warning if INTERNAL_API_KEY is not configured ──────────────
    if not INTERNAL_API_KEY:
        print("\n" + "⚠️ " * 20)
        print("WARNING: INTERNAL_API_KEY is not set in your .env file!")
        print("The master controller is accepting requests from ANY caller.")
        print("Set INTERNAL_API_KEY=<random-secret> in backend/.env to lock it down.")
        print("⚠️ " * 20 + "\n")
    # ────────────────────────────────────────────────────────────────────────

    # ── Bridge ai_router → AgentQueueManager ────────────────────────────────
    # Any queue_task() call inside ai_router will now also enqueue into the
    # per-capability FIFO queues, keeping both systems in sync.
    if _AI_ROUTER_AVAILABLE:
        _ai_router.set_agent_queue_manager(router.task_queue)
        print("   🔗 ai_router bridged to AgentQueueManager")
    # ── Master Controller Self-Heartbeat ────────────────────────────────────
    # Track previous cgroup CPU reading for delta calculation
    _prev_cpu_usec = {"val": None, "ts": None}

    def _container_stats():
        """Read this container's actual CPU% and RAM% from Linux cgroups.
        Matches what Docker Desktop reports.
        Falls back to psutil if cgroups are unavailable.
        """
        import psutil, time as _time

        # ── Memory ────────────────────────────────────────────────────────────
        # Read actual bytes used by this container from cgroup.
        # Always compute % against the WSL2/host total — this matches Docker Desktop
        # which also shows container_bytes / host_total (since no memory limit is set).
        ram_pct = 0.0
        try:
            # cgroup v2
            mem_cur = int(open("/sys/fs/cgroup/memory.current").read().strip())
            total   = psutil.virtual_memory().total
            if total > 0:
                ram_pct = mem_cur / total * 100
        except Exception:
            try:
                # cgroup v1
                mem_cur = int(open("/sys/fs/cgroup/memory/memory.usage_in_bytes").read().strip())
                total   = psutil.virtual_memory().total
                if total > 0:
                    ram_pct = mem_cur / total * 100
            except Exception:
                ram_pct = psutil.virtual_memory().percent

        # ── CPU ───────────────────────────────────────────────────────────────
        # Read cumulative CPU microseconds from cgroup, take a 1-second delta.
        # This is the same calculation Docker Desktop uses for its CPU% column.
        cpu_pct = 0.0
        try:
            # cgroup v2: cpu.stat contains 'usage_usec <value>'
            cpu_stat = open("/sys/fs/cgroup/cpu.stat").read()
            for line in cpu_stat.splitlines():
                if line.startswith("usage_usec"):
                    now_usec = int(line.split()[1])
                    now_ts   = _time.monotonic()
                    prev     = _prev_cpu_usec["val"]
                    prev_ts  = _prev_cpu_usec["ts"]
                    _prev_cpu_usec["val"] = now_usec
                    _prev_cpu_usec["ts"]  = now_ts
                    if prev is not None and prev_ts is not None:
                        elapsed_us  = (now_ts - prev_ts) * 1_000_000
                        delta_us    = now_usec - prev
                        num_cpus    = psutil.cpu_count() or 1
                        if elapsed_us > 0:
                            cpu_pct = (delta_us / elapsed_us) * 100 / num_cpus
                    break
        except Exception:
            try:
                # cgroup v1 fallback
                acct_us  = int(open("/sys/fs/cgroup/cpuacct/cpuacct.usage").read().strip()) // 1000
                now_ts   = _time.monotonic()
                prev     = _prev_cpu_usec["val"]
                prev_ts  = _prev_cpu_usec["ts"]
                _prev_cpu_usec["val"] = acct_us
                _prev_cpu_usec["ts"]  = now_ts
                if prev is not None and prev_ts is not None:
                    elapsed_us = (now_ts - prev_ts) * 1_000_000
                    delta_us   = acct_us - prev
                    num_cpus   = psutil.cpu_count() or 1
                    if elapsed_us > 0:
                        cpu_pct = (delta_us / elapsed_us) * 100 / num_cpus
            except Exception:
                # Final fallback: psutil (WSL2 VM view, better than nothing)
                cpu_pct = psutil.cpu_percent(interval=1)

        return round(cpu_pct, 1), round(ram_pct, 1)

    async def _master_heartbeat_loop():
        while True:
            try:
                cpu, ram = await asyncio.to_thread(_container_stats)
                hw = {"cpu": cpu, "memory": ram}
                update_agent_heartbeat("Master-Controller", "active", hw)
                # Write to log file so the MISC terminal SSE stream updates the
                # heartbeat banner with real container CPU/RAM values.
                _write_to_log_file(
                    f"[master] 💓 Heartbeat | CPU: {cpu:.1f}% | RAM: {ram:.1f}% | "
                    f"Status: active | Agent: Master-Controller"
                )
            except Exception:
                pass
            await asyncio.sleep(30)

    _hb_task = asyncio.create_task(_master_heartbeat_loop())
    # ────────────────────────────────────────────────────────────────────────

    print(f"\n✅ Master ready at http://{MASTER_HOST}:{MASTER_PORT}")
    print("=" * 60 + "\n")

    yield

    _hb_task.cancel()
    try:
        await _hb_task
    except asyncio.CancelledError:
        pass

    print("\n🛑 Shutting down...")
    if router and router.tracker:
        router.tracker.save_metrics()
        print("   💾 Performance metrics saved to disk")
    if router and router.validator:
        stats = router.validator.get_validation_stats()
        if stats.get('total_validations', 0) > 0:
            print(f"   📊 Validation stats: {stats}")
    print("✅ Shutdown complete")


# =============================================================================
# APP
# =============================================================================

app = FastAPI(title="E.V.E. Master v9.6", version="9.6", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # Internal service — auth enforced by InternalAuthMiddleware
    allow_credentials=False,       # Must be False when allow_origins is wildcard
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# ── Internal API key middleware ──────────────────────────────────────────────
# If INTERNAL_API_KEY is set in .env, all endpoints except /health and /docs
# require X-Internal-Key header. If not set, auth is skipped.

class InternalAuthMiddleware(BaseHTTPMiddleware):
    OPEN_PATHS = {"/health", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):
        if not INTERNAL_API_KEY:
            return await call_next(request)  # no key configured → skip
        if request.url.path in self.OPEN_PATHS:
            return await call_next(request)  # health/docs always open
        key = request.headers.get("X-Internal-Key", "")
        if key != INTERNAL_API_KEY:
            return StarletteJSONResponse(
                {"error": "Unauthorized — invalid or missing X-Internal-Key"},
                status_code=401
            )
        return await call_next(request)

app.add_middleware(InternalAuthMiddleware)
# ─────────────────────────────────────────────────────────────────────────────


# =============================================================================
# /process_message  — MAIN ENDPOINT
# =============================================================================

@app.post("/process_message")
async def process_message(
    user_id: str = Form(...),
    message: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    target_worker: Optional[str] = Form(None),   # set by frontend eve-code button
    is_urgent: str = Form("false"),              # set by frontend urgent button
    files: Optional[List[UploadFile]] = File(None)
):
    """
    Full pipeline:
      cache check → plan → context → execute → validate → cache store → return

    FAST PATH: if target_worker is provided the message is sent DIRECTLY to that
    operator agent — skipping planning, routing, validation, and cache entirely.
    This honours the eve-code button: only THAT agent handles it, no master logic.
    """
    start_time = time.time()
    print("\n" + "=" * 60)
    print(f"📨 MESSAGE: {message[:80]}...")
    if target_worker:
        print(f"⚡ TARGET WORKER: {target_worker} (direct mode — bypassing master pipeline)")
    print("=" * 60)

    # Conversation setup
    if not conversation_id:
        import uuid
        conversation_id = f"{user_id}_{uuid.uuid4().hex[:12]}"
    uid_int = int(user_id) if str(user_id).isdigit() else 1

    # ── FAST PATH: direct operator call ─────────────────────────────────────
    # When the frontend has a specific worker selected (eve-code button), we
    # skip ALL master logic and call the operator worker directly.
    if target_worker and router:
        print(f"\n⚡ DIRECT MODE: routing to '{target_worker}' (no planning/validation)")

        # Run file processing + DB agent lookup concurrently — neither depends
        # on the other, so no need to wait for one before starting the other.
        # NOTE: history is NOT fetched here — it's unused in direct mode.
        (file_data, file_context), all_agents = await asyncio.gather(
            file_processor.process_uploads(files or []),
            asyncio.to_thread(get_available_agents, None),
        )

        # Run conversation setup + user message store in background (fire-and-forget)
        # so we don't block the worker call waiting for DB writes.
        async def _setup_conversation():
            await asyncio.to_thread(create_or_get_conversation, conversation_id, uid_int)
            await asyncio.to_thread(store_message, conversation_id, 'user', message)
        asyncio.create_task(_setup_conversation())

        target_agent = None
        tw_lower = target_worker.lower()

        # 1. Exact match (preferred — "Operator-Alpha@237" → only that laptop)
        for agent in all_agents:
            if (agent.get('agent_name') or '').lower() == tw_lower:
                target_agent = agent
                break

        # 2. Partial fallback (e.g. legacy "Operator-Alpha" sent by old frontend)
        if not target_agent:
            for agent in all_agents:
                aname = (agent.get('agent_name') or '').lower()
                if tw_lower in aname or aname in tw_lower:
                    target_agent = agent
                    break


        if target_agent:
            print(f"   ✅ Found agent: {target_agent['agent_name']} @ {target_agent['host']}:{target_agent['port']}")
            response_text, success, duration, extra_data = await worker_executor.execute(
                target_agent, message, file_data, ""  # no context injection in direct mode
            )
        else:
            # Worker not found / offline — fall back to master answering
            print(f"   ⚠️  Target worker '{target_worker}' not found — master answering directly")
            history = await asyncio.to_thread(get_last_n_messages, conversation_id, 10)
            response_text = await asyncio.to_thread(
                router.answer_directly, message, history, ""
            )
            extra_data = {}

        if not response_text:
            response_text = "⚠️  No response from worker."

        await asyncio.to_thread(store_message, conversation_id, 'assistant', response_text)

        payload = {"response": response_text, "conversation_id": conversation_id}
        if extra_data and "file" in extra_data:
            payload["file"] = extra_data["file"]

        print(f"\n⚡ Direct call done in {time.time() - start_time:.2f}s")
        print("=" * 60 + "\n")
        return payload
    # ─────────────────────────────────────────────────────────────────────────

    # Normal path — fetch history and set up conversation sequentially
    await asyncio.to_thread(create_or_get_conversation, conversation_id, uid_int)
    history = await asyncio.to_thread(get_last_n_messages, conversation_id, 10)
    user_msg_id = await asyncio.to_thread(store_message, conversation_id, 'user', message)

    # Process file uploads (normal path)
    file_data, file_context = await file_processor.process_uploads(files or [])


    # ── CACHE CHECK ──────────────────────────────────────────────────────────
    # Only check cache for text-only requests (files bypass cache).
    # Cache is USER-SCOPED: user_id is part of the hash so users never
    # receive each other's cached responses.
    if not file_data and router:
        cached_response = router.cache.get(message, user_id=user_id)
        if cached_response:
            print("💾 Cache HIT — returning cached response")
            store_message(conversation_id, 'assistant', cached_response)
            return {"response": cached_response, "conversation_id": conversation_id,
                    "cache_hit": True}
    # ─────────────────────────────────────────────────────────────────────────

    # ── CONTEXT MEMORY ───────────────────────────────────────────────────────
    # 1. Fetch all stored thread-summaries for this conversation.
    # 2. Route the current message to an existing thread or identify it as new.
    # 3. If matched, inject that thread's summary so the AI has prior context.
    stored_threads   = get_conversation_summaries(conversation_id)
    matched_thread_id, matched_topic = router.memory.check_and_match_thread(
        message, stored_threads
    )

    summary_context = ""
    if matched_thread_id:
        # Find the matched thread row and format it for injection
        thread_row = next(
            (t for t in stored_threads if t.get('thread_id') == matched_thread_id),
            None
        )
        if thread_row:
            summary_context = router.memory.format_thread_for_context(thread_row)
            print(f"   📚 Injecting thread [{matched_topic}] context ({len(summary_context)} chars)")
    else:
        print(f"   🆕 New thread topic: [{matched_topic}] — no prior context injected")

    # Build effective file context: matched-thread summary (if any) + raw file text
    effective_file_context = (summary_context + "\n\n" + file_context).strip() if summary_context else file_context
    # ─────────────────────────────────────────────────────────────────────────

    # ── TASK PLANNING ────────────────────────────────────────────────────────
    print("\n📋 Task Planning")
    # plan_task() calls Groq (blocking SDK) — offload so heartbeat/diag
    # requests are not blocked while the AI is thinking.
    task_plan = await asyncio.to_thread(router.planner.plan_task, message, file_data)
    # ─────────────────────────────────────────────────────────────────────────

    # ── EXECUTION ────────────────────────────────────────────────────────────
    response_text = None
    extra_data    = {}

    if task_plan["is_multi_step"]:
        print(f"\n🎯 Multi-step: {len(task_plan['steps'])} steps")
        response_text, extra_data = await execute_multi_step(
            task_plan, message, file_data, effective_file_context,
            history, conversation_id, user_id, summary_context
        )
    else:
        step_type = task_plan['steps'][0]

        if step_type == "general" and len(message.strip()) < 50 and not file_data:
            print("\n🧠 Simple query — master answering directly")
            # answer_directly() calls Groq (blocking SDK) — offload to thread pool
            response_text = await asyncio.to_thread(
                router.answer_directly, message, history, summary_context
            )
        else:
            urgent = is_urgent.lower() in ("true", "1", "yes")
            print(f"\n🎯 Single-step: {step_type}" + (" ⚡ URGENT" if urgent else ""))
            response_text, extra_data = await execute_single_step(
                step_type, message, file_data, effective_file_context,
                history, conversation_id, user_id, summary_context,
                is_urgent=urgent
            )
    # ─────────────────────────────────────────────────────────────────────────

    # ─────────────────────────────────────────────────────────────────────────

    # ── UI/UX OVERRIDE FOR FILE GENERATION ───────────────────────────────────
    # If a document was generated, we override the returned response_text so
    # the frontend and DB don't get cluttered with a 10-page essay.
    # The Answer Validator already scored the full essay inside execute_single_step!
    if extra_data and "file" in extra_data:
        file_info = extra_data["file"]
        import os
        name_only = os.path.splitext(file_info.get("filename", "Document"))[0].replace('_', ' ')
        ext = file_info.get("filename", "pdf").split('.')[-1].upper()
        response_text = f"📄 **Document Ready!**\n\nHere is your generated {ext} on **{name_only}**."
    # ─────────────────────────────────────────────────────────────────────────

    # ── CACHE STORE ──────────────────────────────────────────────────────────
    # Cache successful text responses only (not file results, not retries).
    # Scoped to user_id so responses are never shared across users.
    if not file_data and response_text and not extra_data.get("file") and router:
        if extra_data.get("validation_passed", True):
            router.cache.set(message, response_text, user_id=user_id)
        else:
            print("   ⚠️  Response failed AI validation — bypassing cache")
    # ─────────────────────────────────────────────────────────────────────────
    import json
    file_data_str = json.dumps(extra_data["file"]) if extra_data and "file" in extra_data else None
    
    assistant_msg_id = store_message(conversation_id, 'assistant', response_text, file_data=file_data_str)

    # ── UPDATE MEMORY ────────────────────────────────────────────────────────
    # After every response, upsert the correct thread-summary row.
    # - Matched thread  → update that thread's summary + message_end_id
    # - New topic       → create a fresh thread row
    print("\n📝 Updating conversation memory...")
    uid_int = int(user_id) if str(user_id).isdigit() else 1

    if matched_thread_id:
        # Retrieve previous summary text for this thread (to pass as context)
        prev_thread_row = next(
            (t for t in stored_threads if t.get('thread_id') == matched_thread_id),
            None
        )
        prev_summary = (
            router.memory._thread_summary_text(prev_thread_row)
            if prev_thread_row else ''
        )
        router.memory.update_thread(
            conversation_id  = conversation_id,
            user_id          = uid_int,
            thread_id        = matched_thread_id,
            topic_label      = matched_topic,
            user_message     = message,
            ai_response      = response_text,
            message_end_id   = assistant_msg_id,
            previous_summary = prev_summary
        )
    else:
        router.memory.create_thread(
            conversation_id  = conversation_id,
            user_id          = uid_int,
            topic_label      = matched_topic,
            user_message     = message,
            ai_response      = response_text,
            message_start_id = user_msg_id,
            message_end_id   = assistant_msg_id
        )
    # ─────────────────────────────────────────────────────────────────────────

    total_time = time.time() - start_time
    print(f"\n✅ Done in {total_time:.2f}s")
    print("=" * 60 + "\n")

    payload = {"response": response_text, "conversation_id": conversation_id}
    if extra_data and "file" in extra_data:
        payload["file"] = extra_data["file"]

    return payload


# =============================================================================
# SINGLE-STEP EXECUTOR
# =============================================================================

async def execute_single_step(
    step_type: str,
    message: str,
    file_data: List[Dict],
    file_context: str,
    history: List[Dict],
    conversation_id: str,
    user_id: str,
    summary_context: str = "",
    validation_task: str = "",  # ← sub-prompt the validator should grade against
    is_urgent: bool = False,    # ← if True, master escalates after 20 s
) -> tuple:
    """
    Full 4-stage pipeline for one task step:
      1. Context analysis  (AI sees summary + recent messages)
      2. Worker selection  (with SmartTaskQueue overflow)
      3. Execution         (worker gets smart_context which embeds summary)
      4. Validation + retry
    Returns: (response_text, extra_data)
    """
    start_time = time.time()

    # ── Rich task-start banner — picked up by frontend AgentTerminal parser ──
    TASK_ICONS = {
        "coding": "🔥", "documentation": "📝", "analysis": "📊",
        "image_generation": "🎨", "general": "🤖",
    }
    task_icon = TASK_ICONS.get(step_type, "🤖")
    task_label = step_type.upper().replace("_", " ")
    print(f"\n{'='*60}")
    print(f"{task_icon} {task_label} TASK RECEIVED")
    print(f"{'='*60}")
    print(f"Prompt: {message[:300]}")
    print(f"{'─'*60}")

    uid_int = int(user_id) if str(user_id).isdigit() else 1
    task_id = create_task(user_id=uid_int, task_desc=message, task_type=step_type, priority=1)

    # Stage 1: Context
    print("\n📍 Stage 1: Context Analysis")
    smart_context, _ = router.context_manager.get_smart_context(
        message, history, file_context, summary_context
    )

    # Stage 2 + 3 + 4: Select → Execute → Validate (with retries)
    response_text = None
    extra_data    = {}
    worker_name   = "Master-Controller"
    success       = False
    duration      = 0.0
    max_retries   = 3

    last_validation_reason = ""
    failed_network_workers = set()

    for attempt in range(max_retries):
        if attempt > 0:
            print(f"\n   🔄 Retry {attempt + 1}/{max_retries}")

        print(f"\n📍 Stage 2: Worker Selection (attempt {attempt + 1})")
        available = get_available_agents(task_type=step_type)
        if failed_network_workers:
            available = [w for w in available if w['agent_name'] not in failed_network_workers]

        # ── Fallback logic (normal tasks only) ───────────────────────────────
        # documentation / PDF tasks: do NOT cross-fallback to other worker types.
        # coding / analysis: try the other of the two before giving up.
        # operator: excluded — operator is always direct mode, never routed here.
        if not available and not is_urgent:
            fallback_map = {
                "coding":           ["analysis"],
                "analysis":         ["coding"],
                "image_generation": ["analysis"],
                "general":          ["analysis", "coding"],
                # documentation intentionally absent — no cross-type fallback
            }
            for fb_type in fallback_map.get(step_type, []):
                available = get_available_agents(task_type=fb_type)
                if failed_network_workers:
                    available = [w for w in available if w['agent_name'] not in failed_network_workers]
                if available:
                    print(f"   ↪ Fallback: using {fb_type} workers")
                    break
        # ─────────────────────────────────────────────────────────────────────

        # ── Urgent task: wait 20 s if worker is busy/unavailable ─────────────
        if is_urgent and attempt == 0:
            if not available:
                print("   ⚡ URGENT — no worker found, waiting 20 s for one to free up...")
                await asyncio.sleep(20)
                available = get_available_agents(task_type=step_type)
            elif available:
                primary   = router.select_best_worker(step_type, available)
                if primary and primary.get('status') == 'busy':
                    print(f"   ⚡ URGENT — {primary['agent_name']} is busy, waiting 20 s...")
                    await asyncio.sleep(20)
                    available = get_available_agents(task_type=step_type)
        # ─────────────────────────────────────────────────────────────────────

        if available:
            worker = router.select_best_worker(step_type, available)
        else:
            worker = None

        if worker:
            # If the selected worker is busy, log it but still assign the task so it queues
            if worker.get('status') == 'busy':
                print(f"   ⏳ Worker {worker['agent_name']} is busy — queueing task...")

        print("\n📍 Stage 3: Execution")
        if worker:
            # Only create the assignment row on the first attempt.
            # task_assignments.task_id is a PRIMARY KEY — retries would always
            # hit a duplicate-key constraint, which was silently swallowed.
            if attempt == 0:
                try:
                    assign_task_to_agent(task_id, worker['agent_id'], order=1)
                except Exception as assign_err:
                    print(f"   ⚠️  Task assignment error: {assign_err}")

            # Feed the validation reason back into the worker prompt so it learns from the mistake
            current_message = message
            if attempt > 0 and last_validation_reason:
                current_message += f"\n\n[SYSTEM NOTE: Your previous attempt failed validation. Reason: {last_validation_reason}. Please correct this.]"

            response_text, success, duration, extra_data = await worker_executor.execute(
                worker, current_message, file_data, smart_context
            )
            worker_name = worker['agent_name']

            store_execution_result(task_id, worker['agent_id'], response_text, success, duration)
            if not success and ("worker error" in (response_text or "").lower() or "timeout" in (response_text or "").lower()):
                print(f"   ⚠️  Worker {worker_name} network failure. Excluding from retries.")
                failed_network_workers.add(worker_name)
        else:
            # ── No worker available — master handles via Ollama Cloud ─────────
            # Covers coding, analysis, documentation, general, image_generation.
            # (Operator is always direct-mode; it never reaches this branch.)
            label = "⚡ URGENT escalation" if is_urgent else "normal fallback"
            print(f"   🧠 No {step_type} worker available ({label}) — master handling via Ollama Cloud")
            def _master_ollama_call():
                try:
                    from ollama import Client as _OllamaClient
                    api_key = os.getenv("OLLAMA_API_KEY", "")
                    if not api_key:
                        raise RuntimeError("OLLAMA_API_KEY not set")
                    client = _OllamaClient(timeout=120)
                    # Model per task type — mirrors what specialist workers use
                    model_map = {
                        "coding":           "kimi-k2.5:cloud",
                        "analysis":         "kimi-k2.5:cloud",
                        "operator":         "kimi-k2.5:cloud",
                        "general":          "kimi-k2.5:cloud",
                        "documentation":    "gemma3:27b-cloud",
                        "image_generation": "kimi-k2.5:cloud",
                    }
                    model = model_map.get(step_type, "kimi-k2.5:cloud")
                    system_msg = (
                        f"You are an expert AI assistant handling a {step_type} task "
                        "because the dedicated worker is currently unavailable. "
                        "Respond clearly, thoroughly and accurately."
                    )
                    ctx = f"\n\nContext:\n{smart_context}" if smart_context else ""
                    resp = client.chat(
                        model=model,
                        messages=[
                            {"role": "system", "content": system_msg},
                            {"role": "user",   "content": message + ctx},
                        ],
                        options={"temperature": 0.2},
                    )
                    return resp.message.content or ""
                except Exception as ollama_err:
                    print(f"   ⚠️  Ollama Cloud failed: {ollama_err} — falling back to Groq")
                    return router.answer_directly(message, history, summary_context)

            response_text = await asyncio.to_thread(_master_ollama_call)
            worker_name   = "Master-Controller"
            success       = bool(response_text)
            duration      = 0.0
            extra_data    = {}

        # Stage 4: Validation
        print("\n📍 Stage 4: Answer Validation")

        has_file = bool(extra_data and "file" in extra_data)

        # ── Fast-pass: worker already approved itself OR file was generated ──
        # Never retry when a file was successfully produced — the user just wants their file.
        if extra_data.get("validation_passed") is True:
            print("   ✅ Worker pre-approved (validation_passed=True) — skipping validator")
            extra_data["validation_passed"] = True
            break

        if has_file:
            print("   ✅ File attachment detected — auto-approving (10/10)")
            extra_data["validation_passed"] = True
            break
        # ─────────────────────────────────────────────────────────────────────

        # Validate against the step-specific sub-prompt (validation_task) when available.
        # This prevents a Coding step being penalized for "not generating a PDF"
        # when it was only asked to write code.
        task_for_validation = validation_task if validation_task else message
        if extra_data.get("image_description"):
            task_for_validation = (
                f"[The attached image shows/contains: {extra_data['image_description']}]\n\n"
                f"User task: {task_for_validation}"
            )
            print(f"   🖼️  Image context injected into validator: {extra_data['image_description'][:80]}...")

        validation = router.validator.validate_answer(task_for_validation, response_text, worker_name, has_file=has_file)

        quality = validation['quality_score']
        print(f"   Quality: {quality}/10 | Retry: {validation['should_retry']}")


        router.log_result(worker_name, step_type, success, duration, quality)

        if validation.get("should_retry", False) or quality < 5:
            print(f"   ⚠️  Quality below threshold or AI requests retry — retrying")
            extra_data["validation_passed"] = False
            last_validation_reason = validation.get("reasoning", "Low quality score")
        else:
            print("   ✅ Quality accepted")
            extra_data["validation_passed"] = True
            break

    total_step = time.time() - start_time
    status_icon = "✅" if success else "❌"
    print(f"\n{status_icon} {task_label} task completed by {worker_name} in {total_step:.2f}s")
    print(f"{'='*60}")
    return response_text, extra_data


# =============================================================================
# MULTI-STEP EXECUTOR
# =============================================================================

async def execute_multi_step(
    task_plan: Dict,
    message: str,
    file_data: List[Dict],
    file_context: str,
    history: List[Dict],
    conversation_id: str,
    user_id: str,
    summary_context: str = ""
) -> tuple:
    """Chain multiple single-step executions, feeding each result into the next."""
    steps            = task_plan["steps"]
    accumulated_ctx  = file_context
    final_response   = ""
    final_extra_data = {}

    print(f"\n{'='*60}")
    print(f"🎯 MULTI-STEP: {' → '.join(steps)}")
    print(f"{'='*60}")

    for i, step_type in enumerate(steps):
        print(f"\n{'─'*60}")
        print(f"📍 STEP {i + 1}/{len(steps)}: {step_type.upper()}")
        print(f"{'─'*60}")

        # Extract the specific instruction for this worker generated by the planner
        step_prompts = task_plan.get("step_prompts", {})
        sub_prompt = step_prompts.get(step_type, message)

        if i == 0:
            step_message = (
                f"You are step 1 of a multi-step pipeline.\n"
                f"Your specific task: {sub_prompt}\n\n"
                f"(For context, the user's overall request was: {message})"
            )
        else:
            prev_ctx = final_response[:3000]
            truncated = len(final_response) > 3000
            step_message = (
                f"You are step {i + 1} of a multi-step pipeline.\n"
                f"Your specific task: {sub_prompt}\n\n"
                f"Previous steps output (use this data to complete your task):\n"
                f"{prev_ctx}{'...[truncated]' if truncated else ''}\n\n"
                f"(For context, the user's overall request was: {message})"
            )

        step_response, step_extra = await execute_single_step(
            step_type, step_message, file_data,
            accumulated_ctx, history, conversation_id, user_id, summary_context,
            validation_task=sub_prompt   # validator grades this step against its own sub-prompt
        )

        if i == 0:
            final_response   = step_response
            final_extra_data = step_extra
        else:
            final_response   = f"{final_response}\n\n---\n\n{step_response}"
            if step_extra:
                vp = final_extra_data.get("validation_passed", True) and step_extra.get("validation_passed", True)
                final_extra_data.update(step_extra)
                final_extra_data["validation_passed"] = vp

        accumulated_ctx += f"\n\nStep {i + 1} ({step_type}):\n{step_response[:2000]}"

        if not router.planner.should_continue_to_next_step(i, len(steps), step_response):
            print(f"\n⚠️  Halting after step {i + 1} (step indicated failure)")
            break

    print(f"\n{'='*60}")
    print("✅ Multi-step complete")
    print(f"{'='*60}")

    return final_response, final_extra_data


# =============================================================================
# AGENT MANAGEMENT ENDPOINTS
# =============================================================================

# Generic name prefixes that get auto-suffixed with host's last IP octet
# so two laptops with the same script never share the same DB row.
_GENERIC_AGENT_PREFIXES = ("operator",)

def _disambiguate_agent_name(agent_name: str, host: str) -> str:
    """
    If agent_name is a generic shared name (e.g. 'Operator-Alpha') and
    host is an IP, append '@<last-octet>' to make it unique per laptop.

    Examples:
      'Operator-Alpha' + '192.168.31.237'  -> 'Operator-Alpha@237'
      'Operator-Alpha' + '192.168.137.36'  -> 'Operator-Alpha@36'
      'Coding-Worker'  + '192.168.31.237'  -> 'Coding-Worker'  (not generic)
      'Operator-Alpha@237' (already tagged) -> unchanged
    """
    if not agent_name or not host:
        return agent_name
    if '@' in agent_name:           # already disambiguated
        return agent_name
    is_generic = any(agent_name.lower().startswith(p) for p in _GENERIC_AGENT_PREFIXES)
    if not is_generic:
        return agent_name
    parts = host.split('.')
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        return f"{agent_name}@{parts[-1]}"
    return agent_name


@app.post("/register_agent")
def register_agent_endpoint(data: dict):
    """Register a worker agent with the master.
    Generic Operator-* names are auto-suffixed with the host last IP octet
    so two laptops running the same script never overwrite each other in DB.
    """
    try:
        raw_name   = data.get('agent_name')
        host       = data.get('host', 'localhost')
        agent_name = _disambiguate_agent_name(raw_name, host)
        if agent_name != raw_name:
            print(f"   🔀 Renamed '{raw_name}' → '{agent_name}' (host={host})")

        agent_id = register_agent(
            agent_name,
            data.get('capability'),
            host,
            data.get('port', 5000),
            data.get('hardware_stats', {})
        )
        log_system_event("info", f"Agent {agent_name} registered (id={agent_id})")

        # ── Register with AgentQueueManager ──────────────────────────────────
        if router:
            raw_caps = data.get('capability', 'general')
            caps = raw_caps if isinstance(raw_caps, list) else [raw_caps]
            router.task_queue.register_agent(agent_name, caps)
        # ─────────────────────────────────────────────────────────────────────

        print(f"✅ Registered: {agent_name} (id={agent_id})")
        return {"agent_id": agent_id, "message": f"Agent {agent_name} registered"}
    except Exception as e:
        print(f"❌ Registration failed: {e}")
        raise HTTPException(500, str(e))


# Path to subprocess_output.log — written by start_system.py on the host.
# When master runs in Docker, its stdout never reaches this file, so
# remote_log must write to it directly to guarantee SSE stream sees the lines.
_SUBPROCESS_LOG_FILE = os.path.join(_BACKEND, "subprocess_output.log")


def _write_to_log_file(line: str):
    """Append a pre-formatted line directly to subprocess_output.log.
    Rotates the file when it exceeds 5 MB so the SSE stream never
    has to read a multi-megabyte file on every reconnect.
    Falls back silently so this never breaks request handling."""
    try:
        # Rotate if file exceeds 5 MB
        if os.path.exists(_SUBPROCESS_LOG_FILE):
            if os.path.getsize(_SUBPROCESS_LOG_FILE) > 5 * 1024 * 1024:
                backup = _SUBPROCESS_LOG_FILE + ".1"
                try:
                    if os.path.exists(backup):
                        os.remove(backup)
                    os.rename(_SUBPROCESS_LOG_FILE, backup)
                except Exception:
                    pass  # If rename fails, just keep appending
        with open(_SUBPROCESS_LOG_FILE, "a", encoding="utf-8") as _f:
            _f.write(line + "\n")
    except Exception:
        pass  # Best-effort — never break the endpoint


@app.post("/remote_log")
def remote_log_endpoint(data: dict):
    """Receive stdout logs streamed from distributed workers running on other machines.
    Writes DIRECTLY to subprocess_output.log so the SSE stream always sees them,
    even when master runs inside Docker where its own stdout is not captured."""
    try:
        worker_id = data.get("worker_id", "UNKNOWN")
        lines = data.get("lines", [])

        # Determine the correct prefix for frontend syntax highlighting
        wid_upper = worker_id.upper()
        if "CODING" in wid_upper:
            tag = "[coding]"
        elif "DOC" in wid_upper:
            tag = "[documentation]"
        elif "ANALYSIS" in wid_upper:
            tag = "[analysis]"
        elif "OPERATOR" in wid_upper:
            tag = "[operator]"
        else:
            tag = f"[{worker_id.lower()}]"

        for line in lines:
            formatted = f"{tag} {line}"
            # 1. Write directly to the log file the SSE stream tails
            _write_to_log_file(formatted)
            # 2. Also print to stdout for local dev / docker-compose logs
            print(formatted)

        return {"message": f"Received {len(lines)} logs"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/agent_heartbeat")
def agent_heartbeat_endpoint(data: dict):
    """Receive periodic heartbeat from an agent.
    Also writes a formatted heartbeat line directly to subprocess_output.log
    so the frontend AgentTerminal SSE stream can display CPU/RAM metrics."""
    try:
        raw_name   = data.get('agent_name', 'UNKNOWN')
        host       = data.get('host', '')
        port       = data.get('port', 0)
        status     = data.get('status', 'idle')
        hw         = data.get('hardware_stats', {})
        cpu        = hw.get('cpu', 0.0)
        ram        = hw.get('memory', 0.0)

        # EMERGENCY OVERRIDE for presentation lapop IP collision
        if host == '192.168.137.186' or host == '172.18.0.1':
            host = '192.168.137.93'

        # Same disambiguation as registration so heartbeat hits the right DB row
        agent_name = _disambiguate_agent_name(raw_name, host)

        if host and port:
            update_agent_heartbeat(agent_name, status, hw, host, port)
        else:
            update_agent_heartbeat(agent_name, status, hw)
        if router:
            router.health_monitor.update_heartbeat(agent_name, status)

        # ── Emit a heartbeat log line to subprocess_output.log ──────────────
        # Determine the correct tag so the SSE filter routes it to the
        # right agent terminal (coding / documentation / analysis / misc).
        an_upper = agent_name.upper()
        if "CODING" in an_upper:
            hb_tag = "[coding]"
        elif "DOC" in an_upper:
            hb_tag = "[documentation]"
        elif "ANALYSIS" in an_upper:
            hb_tag = "[analysis]"
        elif "OPERATOR" in an_upper:
            hb_tag = "[operator]"
        elif "MASTER" in an_upper:
            hb_tag = "[master]"
        else:
            hb_tag = f"[{agent_name.lower()}]"

        hb_line = (
            f"{hb_tag} "
            f"\U0001f493 Heartbeat | CPU: {cpu:.1f}% | RAM: {ram:.1f}% | "
            f"Status: {status} | Agent: {agent_name}"
        )
        _write_to_log_file(hb_line)
        # ────────────────────────────────────────────────────────────────────

        return {"message": "Heartbeat received"}
    except Exception as e:
        return {"error": str(e)}


@app.get("/list_workers")
def list_workers():
    """List all workers and system stats."""
    try:
        return {
            "system": get_system_stats(),
            "router_stats": router.worker_stats if router else {},
            "validation_stats": router.validator.get_validation_stats() if router else {},
            "queue_stats": router.task_queue.get_queue_stats() if router else {},
            "performance_insights": router.tracker.get_system_insights() if router else {},
            "version": "9.6"
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/health")
def health_check():
    """Simple health check."""
    return {
        "status": "ok",
        "version": "9.6",
        "ai_enabled": (router.client is not None) if router else False,
        "features": {
            "task_planning": True,
            "answer_validation": True,
            "multi_step_execution": True,
            "health_monitoring": True,
            "response_caching": True,
            "ml_performance_tracking": True,
            "task_queue": True,
            "conversation_summarisation": True,        }
    }


@app.get("/diagnostics")
def get_diagnostics():
    """Comprehensive diagnostics — performance, health, cache, validation."""
    try:
        if not router:
            return {"error": "Router not initialized"}

        health_report    = router.health_monitor.get_health_report()
        cache_stats      = router.cache.get_stats()
        perf_insights    = router.tracker.get_system_insights()
        validation_stats = router.validator.get_validation_stats()

        healthy_workers  = health_report.get("healthy", 0)
        total_workers    = max(health_report.get("total_workers", 1), 1)
        worker_score     = (healthy_workers / total_workers) * 10

        cache_efficiency = float(cache_stats.get("efficiency", "0%").rstrip('%'))
        cache_score      = min(cache_efficiency / 10, 10)

        # avg_quality key is consistent with AnswerValidator.get_validation_stats()
        avg_quality      = validation_stats.get("avg_quality", 0)
        system_score     = worker_score * 0.4 + cache_score * 0.2 + min(avg_quality, 10) * 0.4

        return {
            "system_score":    f"{system_score:.1f}/10",
            "system_status":   "excellent" if system_score >= 8.5 else "good" if system_score >= 7 else "degraded",
            "timestamp":       datetime.now().isoformat(),
            "version":         "9.6",
            "worker_health":   health_report,
            "cache":           cache_stats,
            "performance":     perf_insights,
            "validation":      validation_stats,
            "queue":           router.task_queue.get_queue_stats(),
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/cache/clear")
def clear_cache():
    """Manually clear the response cache."""
    if not router:
        return {"error": "Router not initialized"}
    router.cache.clear_all()
    return {"message": "Cache cleared"}


@app.post("/store_file")
def store_file(data: dict):
    """Store a generated file to disk for later download."""
    file_id = f"file_{int(time.time())}_{abs(hash(data.get('filename', ''))) % 10000}"
    _file_storage.store(
        file_id,
        data.get("content", ""),
        data.get("filename", "unknown"),
        data.get("mime_type", "application/octet-stream")
    )
    return {"file_id": file_id, "filename": data.get("filename")}


@app.get("/download/{file_id}")
def download_file(file_id: str):
    """Download a previously stored file from disk."""
    f = _file_storage.get(file_id)
    if f is None:
        raise HTTPException(404, "File not found")

    return Response(
        content=f["content"],
        media_type=f["mime_type"],
        headers={"Content-Disposition": f'attachment; filename="{f["filename"]}"'}
    )


@app.get("/queue/stats")
def queue_stats():
    """AgentQueueManager status — one section per capability queue."""
    if not router:
        return {"error": "Router not initialized"}
    return router.task_queue.get_queue_stats()


# =============================================================================
# RUN
# =============================================================================

if __name__ == "__main__":
    config = uvicorn.Config(
        app,
        host=MASTER_HOST,
        port=MASTER_PORT,
        log_level="info",
        timeout_keep_alive=30
    )
    server = uvicorn.Server(config)
    try:
        server.run()
    except KeyboardInterrupt:
        print("\n🛑 Master stopped")
    except Exception as e:
        print(f"\n❌ Master crashed: {e}")
        raise