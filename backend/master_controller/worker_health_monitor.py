"""
Worker Health Monitoring System
Tracks worker health, detects failures, and manages recovery.

FIXED:
- get_health_report() was using list(values).index(w) to find dict keys — O(n²)
  and would break if any two workers had identical health dicts.
  Replaced with direct dict.items() iteration (O(n), correct, clean).
"""

import time
from typing import Dict, List, Optional
import threading


class WorkerHealthMonitor:
    """
    Real-time worker health monitoring with automatic failure detection.
    Tracks heartbeats, records failures, and reports degraded/dead workers.
    """

    def __init__(self):
        self.worker_health: Dict[str, Dict] = {}
        self.health_threshold = 120  # seconds without heartbeat → unhealthy (tasks can take 60-90s)
        self.failure_threshold = 3   # consecutive failures → dead
        self.monitoring_active = False
        self.monitor_thread = None

        print("💓 Worker Health Monitor initialized")

    # =========================================================================
    # HEARTBEAT & FAILURE RECORDING
    # =========================================================================

    def update_heartbeat(self, worker_id: str, status: str = "idle"):
        """Record that a worker is alive and update its status."""
        now = time.time()

        if worker_id not in self.worker_health:
            self.worker_health[worker_id] = {
                "last_heartbeat": now,
                "status": status,
                "consecutive_failures": 0,
                "total_failures": 0,
                "health_status": "healthy",
                "first_seen": now
            }
        else:
            prev_status = self.worker_health[worker_id]["health_status"]
            self.worker_health[worker_id]["last_heartbeat"] = now
            self.worker_health[worker_id]["status"] = status
            self.worker_health[worker_id]["consecutive_failures"] = 0
            self.worker_health[worker_id]["health_status"] = "healthy"

            if prev_status == "dead":
                print(f"   🔄 Worker {worker_id} recovered from dead state")

    def record_failure(self, worker_id: str):
        """Record a task failure for a worker and escalate health status if needed."""
        if worker_id not in self.worker_health:
            return

        w = self.worker_health[worker_id]
        w["consecutive_failures"] += 1
        w["total_failures"] += 1
        failures = w["consecutive_failures"]

        if failures >= self.failure_threshold:
            w["health_status"] = "dead"
            print(f"   💀 Worker {worker_id} marked DEAD after {failures} consecutive failures")
        elif failures >= 2:
            w["health_status"] = "degraded"
            print(f"   ⚠️  Worker {worker_id} marked DEGRADED ({failures} failures)")

    # =========================================================================
    # HEALTH CHECKING
    # =========================================================================

    def check_worker_health(self, worker_id: str) -> str:
        """
        Return current health status of a single worker.
        Automatically marks as 'unhealthy' if heartbeat is stale.
        """
        if worker_id not in self.worker_health:
            return "unknown"

        w = self.worker_health[worker_id]
        time_since_heartbeat = time.time() - w["last_heartbeat"]

        if time_since_heartbeat > self.health_threshold and w["health_status"] != "dead":
            w["health_status"] = "unhealthy"
            print(f"   ⚠️  Worker {worker_id} unhealthy "
                  f"(no heartbeat for {time_since_heartbeat:.1f}s)")

        return w["health_status"]

    def get_healthy_workers(self, worker_type: Optional[str] = None) -> List[str]:
        """
        Return IDs of healthy or degraded workers.
        Optionally filter by type substring (e.g., 'coding', 'doc').
        """
        healthy = []
        for worker_id in list(self.worker_health.keys()):
            status = self.check_worker_health(worker_id)
            if status in ("healthy", "degraded"):
                if worker_type is None or worker_type in worker_id.lower():
                    healthy.append(worker_id)
        return healthy

    # =========================================================================
    # REPORTING
    # =========================================================================

    def get_health_report(self) -> Dict:
        """
        Return a comprehensive health snapshot of all workers.

        FIXED: Previously used list(values).index(w) to find keys — O(n²) and
        broken if two workers shared an identical health dict.
        Now uses direct worker_id iteration (O(n), always correct).
        """
        # Refresh all statuses first
        for worker_id in list(self.worker_health.keys()):
            self.check_worker_health(worker_id)

        healthy = 0
        degraded = 0
        unhealthy = 0
        dead = 0
        worker_details = {}

        for worker_id, health in self.worker_health.items():
            status = health["health_status"]  # Already refreshed above
            if status == "healthy":
                healthy += 1
            elif status == "degraded":
                degraded += 1
            elif status == "unhealthy":
                unhealthy += 1
            elif status == "dead":
                dead += 1

            worker_details[worker_id] = {
                "status": status,
                "last_heartbeat_ago": f"{time.time() - health['last_heartbeat']:.1f}s",
                "consecutive_failures": health["consecutive_failures"],
                "total_failures": health["total_failures"],
                "uptime": f"{(time.time() - health['first_seen']) / 60:.1f} minutes"
            }

        return {
            "total_workers": len(self.worker_health),
            "healthy": healthy,
            "degraded": degraded,
            "unhealthy": unhealthy,
            "dead": dead,
            "workers": worker_details
        }

    # =========================================================================
    # BACKGROUND MONITORING
    # =========================================================================

    def start_monitoring(self):
        """Start a background thread that checks all workers every 5 seconds."""
        if self.monitoring_active:
            return

        self.monitoring_active = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop, daemon=True, name="HealthMonitor"
        )
        self.monitor_thread.start()
        print("   ✅ Background health monitoring started")

    def _monitor_loop(self):
        """Background loop — periodically refreshes health status for all workers."""
        from core.database import cleanup_dead_agents
        while self.monitoring_active:
            time.sleep(5)
            for worker_id in list(self.worker_health.keys()):
                self.check_worker_health(worker_id)
                
            try:
                cleanup_dead_agents()
            except Exception as e:
                print(f"   ⚠️ Database error during dead-agent cleanup: {e}")

    def stop_monitoring(self):
        """Stop the background monitoring thread."""
        self.monitoring_active = False
        print("   🛑 Health monitoring stopped")