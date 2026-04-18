"""
Console Logger - Captures all console output to make it available via API
"""

import sys
from io import StringIO
from threading import Lock
from typing import List
from datetime import datetime
import os

class ConsoleCapture:
    """Captures stdout/stderr and stores in memory buffer"""
    
    def __init__(self, max_lines: int = 10000):
        self.max_lines = max_lines
        self.logs: List[str] = []
        self.lock = Lock()
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr
        # Also write to subprocess log file if it exists
        self.log_file_path = os.environ.get("LOG_FILE")
    
    def write(self, message: str):
        """Called when anything is printed"""
        if message and message.strip():  # Ignore empty lines
            with self.lock:
                timestamp = datetime.now().strftime("%I:%M:%S %p").lower()
                log_entry = f"[{timestamp}] {message.strip()}"
                self.logs.append(log_entry)
                # Keep only recent logs
                if len(self.logs) > self.max_lines:
                    self.logs = self.logs[-self.max_lines:]
                
                # Also write to log file if available
                if self.log_file_path:
                    try:
                        with open(self.log_file_path, 'a', encoding='utf-8', errors='ignore') as f:
                            f.write(log_entry + '\n')
                            f.flush()
                    except Exception as e:
                        pass  # Silently fail if log file write fails
        
        # Also print to original stdout (so you see it in terminal)
        if message:
            self.original_stdout.write(message)
            self.original_stdout.flush()
    
    def flush(self):
        """Required for StringIO compatibility"""
        self.original_stdout.flush()

    def isatty(self):
        """Required by uvicorn/logging — we are not a TTY."""
        return False

    def fileno(self):
        """Delegate to original stdout so logging handlers work."""
        return self.original_stdout.fileno()

    def readable(self):
        return False

    def writable(self):
        return True

    def seekable(self):
        return False
    
    def get_logs(self, limit: int = 100) -> List[str]:
        """Get recent logs"""
        with self.lock:
            return self.logs[-limit:] if self.logs else []
    
    def clear_logs(self):
        """Clear all logs"""
        with self.lock:
            self.logs = []

# Global console capture instance
console_capture = ConsoleCapture()

def setup_console_capture():
    """Redirect stdout and stderr to capture console output"""
    sys.stdout = console_capture
    sys.stderr = console_capture
    print("✅ Console capture initialized")

def get_console_logs(limit: int = 100) -> List[str]:
    """Get recent console logs"""
    return console_capture.get_logs(limit)
