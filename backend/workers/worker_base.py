"""
E.V.E. Worker Base - NEW VERSION with Hardware Monitoring & Auto-Registration
- Auto-registers in AI_Agents table
- Sends hardware metrics in heartbeat
- Supports file processing
"""

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())
import os
import sys
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
import time
import requests
import psutil
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, List, Dict
from threading import Thread

class RemoteLogger:
    def __init__(self, worker_id, master_url, internal_headers):
        self.worker_id = worker_id
        self.master_url = master_url
        self.internal_headers = internal_headers
        self.terminal = sys.stdout
        self.buffer = []
        import threading
        self._lock = threading.Lock()
        self._current_line = ""
        
        # Start flush thread
        Thread(target=self._flush_loop, daemon=True).start()
    
    def write(self, message):
        self.terminal.write(message)
        if not message:
            return
            
        with self._lock:
            # Handle standard line-buffering
            if '\n' in message:
                parts = message.split('\n')
                self._current_line += parts[0]
                if self._current_line.strip() and not self._current_line.strip().startswith("INFO:"):
                    self.buffer.append(self._current_line.strip())
                
                # Middle parts
                for part in parts[1:-1]:
                    if part.strip() and not part.strip().startswith("INFO:"):
                        self.buffer.append(part.strip())
                        
                self._current_line = parts[-1]
            else:
                self._current_line += message
                
    def flush(self):
        self.terminal.flush()
        
    def isatty(self):
        return hasattr(self.terminal, 'isatty') and self.terminal.isatty()
        
    def _flush_loop(self):
        while True:
            time.sleep(1.0)
            lines_to_send = []
            with self._lock:
                if self.buffer:
                    lines_to_send = self.buffer.copy()
                    self.buffer.clear()
            
            if lines_to_send:
                try:
                    requests.post(
                        f"{self.master_url}/remote_log",
                        json={"worker_id": self.worker_id, "lines": lines_to_send},
                        headers=self.internal_headers,
                        timeout=3
                    )
                except Exception:
                    pass


class BaseWorker:
    def __init__(self, worker_id, specialization, port):
        self.worker_id = worker_id
        self.specialization = specialization
        self.port = port
        self.master_host = os.getenv("MASTER_HOST", "localhost")
        if self.master_host == "0.0.0.0":
            self.master_host = "127.0.0.1"
        self.master_port = os.getenv("MASTER_PORT", "80")
        if self.master_port == "80":
            # Flow through Nginx Secure Edge Proxy Guard
            self.master_url = f"http://{self.master_host}/system"
        else:
            self.master_url = f"http://{self.master_host}:{self.master_port}"
        self.is_running = False
        self.agent_id = None  # Will be set after registration
        self._current_status = "idle"  # tracks busy/idle for heartbeats
        self._registered_host = None  # cached LAN IP set at registration time
        
        # Internal auth key for master communication
        self._internal_key = os.getenv("INTERNAL_API_KEY", "")
        self._internal_headers = {"X-Internal-Key": self._internal_key} if self._internal_key else {}
        
        # Hijack stdout to forward logs to master dashboard
        self.remote_logger = RemoteLogger(self.worker_id, self.master_url, self._internal_headers)
        sys.stdout = self.remote_logger
        
        # Explicit dashboard logger queue
        import queue
        self._log_queue = queue.Queue()
        Thread(target=self._process_dashboard_logs, daemon=True).start()
        
        # Create FastAPI app
        self.app = FastAPI(title=f"E.V.E. Worker - {worker_id}")
        
        # Register routes
        self.register_routes()

    def dashboard_log(self, message: str):
        """Prints locally AND forwards to the master dashboard UI."""
        print(message)
        if message and str(message).strip() and not str(message).strip().startswith("INFO:"):
            self._log_queue.put(str(message))

    def _get_lan_ip(self) -> str:
        """Auto-detect this machine's current LAN IP.
        Priority: WORKER_HOST env var → routing-based → getaddrinfo.
        Filters out Docker bridge IPs (172.16-31.x.x) so containerised
        workers report the host machine's real LAN IP, not a virtual one."""
        import socket, ipaddress

        def _is_real_lan(ip: str) -> bool:
            """Return True only for valid, routable LAN IPs."""
            try:
                addr = ipaddress.ip_address(ip)
                if addr.is_loopback or addr.is_link_local or addr.is_unspecified:
                    return False
                # Reject Docker bridge range: 172.16.0.0/12
                if ip.startswith("172."):
                    second = int(ip.split(".")[1])
                    if 16 <= second <= 31:
                        return False
                return True
            except Exception:
                return False

        # Priority 0: Manual override via WORKER_HOST env var (fastest fix for Docker workers)
        env_host = os.getenv("WORKER_HOST", "").strip()
        if env_host and _is_real_lan(env_host):
            return env_host

        # Method 1: routing-based discovery (most reliable cross-platform)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
                if _is_real_lan(ip):
                    return ip
        except Exception:
            pass
        # Method 2: getaddrinfo — iterate all IPs, pick first real LAN one
        try:
            hostname = socket.gethostname()
            for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                ip = info[4][0]
                if _is_real_lan(ip):
                    return ip
        except Exception:
            pass
        return "127.0.0.1"

    def _process_dashboard_logs(self):
        """Background thread that drains log queue and posts to master"""
        import queue
        while True:
            try:
                # Wait for at least one log, block for up to 1 second
                lines = [self._log_queue.get(timeout=1)]
                # Drain whatever else is in the queue immediately
                while not self._log_queue.empty():
                    lines.append(self._log_queue.get_nowait())
                
                if lines:
                    requests.post(
                        f"{self.master_url}/remote_log",
                        json={"worker_id": self.worker_id, "lines": lines},
                        headers=self._internal_headers,
                        timeout=2
                    )
            except queue.Empty:
                pass
            except Exception:
                pass # Silent fail if master is unreachable
    
    def _force_heartbeat(self):
        """Send an immediate heartbeat to notify master of state change instantly"""
        if self.agent_id is None:
            return
        try:
            hw_stats = self.get_hardware_stats()
            requests.post(
                f"{self.master_url}/agent_heartbeat",
                json={
                    "agent_name": self.worker_id,
                    "status": self._current_status,
                    "hardware_stats": hw_stats
                },
                headers=self._internal_headers,
                timeout=2
            )
        except Exception:
            pass

    def get_hardware_stats(self) -> Dict:
        """Get current hardware statistics using psutil"""
        try:
            # CPU usage (percentage)
            cpu_percent = psutil.cpu_percent(interval=0.1)
            
            # Memory usage (percentage)
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            

            return {
                "cpu": round(cpu_percent, 2),
                "memory": round(memory_percent, 2)
            }
        except Exception as e:
            print(f"⚠️  Hardware stats error: {e}")
            return {"cpu": 0.0, "memory": 0.0}
    
    def register_routes(self):
        """Register FastAPI routes with FILE SUPPORT"""
        
        class TaskRequest(BaseModel):
            prompt: str
            timestamp: Optional[str] = None
            files: Optional[List[Dict]] = None  # File support
        
        # Cache whether execute_task accepts files — checked once, not per-request
        import inspect as _inspect
        _accepts_files = (
            hasattr(self, 'execute_task') and
            'files' in _inspect.signature(self.execute_task).parameters
        )

        @self.app.post("/execute")
        async def execute_endpoint(request: TaskRequest):
            self._current_status = "busy"
            Thread(target=self._force_heartbeat, daemon=True).start()
            try:
                if _accepts_files:
                    return await self.execute_task(request.prompt, files=request.files)
                elif hasattr(self, 'execute_task'):
                    return await self.execute_task(request.prompt)
                else:
                    return {"result": "execute_task not implemented", "success": False}
            finally:
                self._current_status = "idle"
                Thread(target=self._force_heartbeat, daemon=True).start()
        
        @self.app.get("/health")
        async def health_endpoint():
            return await self.health_check()
    
    def register_with_master(self, max_retries=5, initial_delay=2):
        """Register this worker with master with retry logic - STORES IN AI_AGENTS TABLE"""
        print(f"🔌 Registering {self.worker_id} with master...")
        print(f"   Master: {self.master_url}")
        print(f"   Specialization: {self.specialization}")
        
        for attempt in range(1, max_retries + 1):
            try:
                import socket

                # Discover this machine's real LAN IP address.
                # Method 1: dummy UDP connect to 8.8.8.8 — reveals the exact interface
                #            used for outbound routing without sending any packets.
                #            Works even without internet access (just needs a default route).
                # Method 2: getaddrinfo() — more reliable than gethostbyname() on Windows
                #            where gethostbyname(hostname) often returns 127.0.0.1.
                # Method 3: WORKER_HOST env var — set this on the agent laptop to override
                #            auto-detection if all else fails.
                #            Example: WORKER_HOST=192.168.1.50 python doc_worker.py
                def get_lan_ip():
                    # Method 1: routing-based discovery (most reliable cross-platform)
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                            s.connect(("8.8.8.8", 80))
                            ip = s.getsockname()[0]
                            if ip and not ip.startswith("127."):
                                return ip
                    except Exception:
                        pass

                    # Method 2: getaddrinfo — avoids 127.0.0.1 pitfall on Windows
                    try:
                        hostname = socket.gethostname()
                        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
                            ip = info[4][0]
                            if ip and not ip.startswith("127."):
                                return ip
                    except Exception:
                        pass

                    # Method 3: last resort — gethostbyname (may be 127.0.0.1 on Windows)
                    try:
                        return socket.gethostbyname(socket.gethostname())
                    except Exception:
                        return "127.0.0.1"

                my_host = os.getenv('WORKER_HOST', get_lan_ip())
                self._registered_host = my_host  # cache for reuse in heartbeats
                
                print("\n" + "=" * 60)
                print("🌐 CROSS-COMPUTER NETWORKING CHECK")
                print("=" * 60)
                print(f"📡 Selected IP for Master to reach this worker: {my_host}")
                print("\n🛑 IF THE MASTER IS ON ANOTHER COMPUTER AND FAILS TO CONNECT:")
                print("1. FIREWALL: You MUST allow 'Python' through Windows Defender Firewall")
                print(f"   for INBOUND connections on port {self.port}.")
                print("2. WRONG IP? If the IP above is a VirtualBox/WSL/VPN adapter,")
                print("   override it by running the script like this:")
                print("   > set WORKER_HOST=192.168.x.x")
                print("   > python your_worker.py")
                print("=" * 60 + "\n")
                
                # Get hardware stats for registration
                hw_stats = self.get_hardware_stats()
                
                response = requests.post(
                    f"{self.master_url}/register_agent",
                    json={
                        "agent_name": self.worker_id,
                        "capability": self.specialization,
                        "host": my_host,
                        "port": self.port,
                        "hardware_stats": hw_stats
                    },
                    headers=self._internal_headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    data = response.json()
                    self.agent_id = data.get('agent_id')
                    print(f"✅ Registered successfully! Agent ID: {self.agent_id}")
                    print(f"   CPU: {hw_stats['cpu']}% | RAM: {hw_stats['memory']}%")
                    return True
                else:
                    print(f"⚠️ Registration attempt {attempt}/{max_retries} failed: HTTP {response.status_code}")
                    
            except requests.exceptions.Timeout:
                print(f"⚠️ Registration attempt {attempt}/{max_retries} timed out")
            except Exception as e:
                print(f"⚠️ Registration attempt {attempt}/{max_retries} failed: {e}")
            
            # Wait before retry with exponential backoff
            if attempt < max_retries:
                delay = initial_delay * (2 ** (attempt - 1))  # 2, 4, 8, 16 seconds
                print(f"   Retrying in {delay} seconds...")
                time.sleep(delay)
        
        print(f"❌ Failed to register after {max_retries} attempts")
        return False
    
    def send_heartbeat(self):
        """Send heartbeat with hardware metrics every 3 seconds.
        Also retries registration if it hasn't succeeded yet."""
        while self.is_running:
            # If not yet registered, retry registration first
            if self.agent_id is None:
                if self.register_with_master(max_retries=1, initial_delay=0):
                    print(f"✅ Late registration succeeded! Agent ID: {self.agent_id}")
            
            try:
                hw_stats = self.get_hardware_stats()
                
                # Reuse the same host IP that was used at registration time
                # so _disambiguate_agent_name on the master always hits the right DB row.
                host = self._registered_host or os.getenv('WORKER_HOST', self._get_lan_ip())
                response = requests.post(
                    f"{self.master_url}/agent_heartbeat",
                    json={
                        "agent_name": self.worker_id,
                        "status": self._current_status,
                        "hardware_stats": hw_stats,
                        "host": host,
                        "port": self.port,
                    },
                    headers=self._internal_headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    # Write directly to the real terminal, NOT through RemoteLogger.
                    # The /agent_heartbeat endpoint already writes a log line to
                    # subprocess_output.log — printing here via RemoteLogger would
                    # re-POST it to /remote_log and create a duplicate in the frontend.
                    self.remote_logger.terminal.write(
                        f"💓 Heartbeat sent | CPU: {hw_stats['cpu']}% | RAM: {hw_stats['memory']}% | Status: {self._current_status}\n"
                    )
                else:
                    print(f"⚠️  Heartbeat warning: {response.status_code}")
                    
            except Exception as e:
                print(f"⚠️  Heartbeat failed: {e}")
            
            time.sleep(30)  # Heartbeat every 30s to reduce DB load on Aiven free-tier
    
    async def execute_task(self, prompt: str, files: list = None):
        """
        This method should be overridden by specific workers
        Supports FILES!
        """
        raise NotImplementedError("Subclass must implement execute_task")
    
    async def health_check(self):
        """Health check endpoint with hardware stats"""
        hw_stats = self.get_hardware_stats()
        return {
            "status": "healthy",
            "worker_id": self.worker_id,
            "agent_id": self.agent_id,
            "specialization": self.specialization,
            "file_support": True,
            "hardware": hw_stats
        }
    
    def start(self):
        """Start the worker"""
        import uvicorn
        
        print(f"\n{'='*60}")
        print(f"🤖 Starting {self.worker_id}")
        print(f"{'='*60}")
        print(f"Specialization: {self.specialization}")
        print(f"Port: {self.port}")
        print(f"Master: {self.master_url}")
        print(f"File Support: ✅ Enabled")
        print(f"Hardware Monitor: ✅ Enabled (CPU, RAM)")
        print(f"{'='*60}\n")
        
        # Try to register with master — if it fails, continue anyway
        # (the heartbeat thread will keep retrying registration)
        self.register_with_master()
        
        # Start heartbeat thread with hardware monitoring
        self.is_running = True
        heartbeat_thread = Thread(target=self.send_heartbeat, daemon=True)
        heartbeat_thread.start()
        
        print(f"\n✅ {self.worker_id} is now running!")
        print(f"📡 Listening on port {self.port}")
        print(f"💓 Sending heartbeats with hardware stats")
        print(f"📎 Ready to receive files!\n")
        
        # Start FastAPI server
        uvicorn.run(
            self.app,
            host="0.0.0.0",
            port=self.port,
            log_level="info"
        )
