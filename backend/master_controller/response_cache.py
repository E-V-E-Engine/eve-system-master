"""
Intelligent Response Caching System
Caches AI responses for duplicate queries to improve speed and reduce API calls

FIXES:
- SHA256 instead of MD5 for hashing (no collision risk)
- Cache is now USER-SCOPED: user_id is part of the key, so different users
  never see each other's cached responses
- Cache persists to disk (cache.json) so it survives master restarts
"""

import hashlib
import time
import json
import os
import threading
from typing import Optional, Dict, List


CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache.json")


class ResponseCache:
    """
    Smart caching for AI responses with user-scoping and disk persistence.
    """

    def __init__(self, ttl_seconds: int = 3600, max_entries: int = 1000):
        self.cache = {}  # {query_hash: {response, timestamp, hit_count, query_preview}}
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._lock = threading.Lock()  # protects cache dict and disk writes
        self.stats = {
            "hits": 0,
            "misses": 0,
            "evictions": 0,
            "total_saved_calls": 0
        }
        self._load_from_disk()
        print(f"💾 Response Cache initialized (TTL: {ttl_seconds}s, Max: {max_entries} entries, persistent)")

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def _load_from_disk(self):
        """Load cache from disk on startup."""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Only load entries that are not yet expired
                now = time.time()
                loaded = 0
                for k, v in data.items():
                    if now - v.get("timestamp", 0) < self.ttl:
                        self.cache[k] = v
                        loaded += 1
                print(f"   💾 Loaded {loaded} valid cache entries from disk")
        except Exception as e:
            print(f"   ⚠️  Cache load failed (starting fresh): {e}")

    def _save_to_disk(self):
        """Persist current cache to disk."""
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self.cache, f)
        except Exception as e:
            print(f"   ⚠️  Cache save failed: {e}")

    # =========================================================================
    # HASHING — SHA256, user-scoped
    # =========================================================================

    def _hash_query(self, message: str, user_id: Optional[str] = None,
                    context: Optional[str] = None) -> str:
        """
        Generate a SHA256 hash for the query.
        user_id is included so different users never share cached responses.
        """
        # Normalize message
        normalized = message.lower().strip()
        # Scope to user so responses are never cross-contaminated
        if user_id:
            normalized = f"user:{user_id}::{normalized}"
        if context:
            normalized += context.lower().strip()
        return hashlib.sha256(normalized.encode()).hexdigest()

    # =========================================================================
    # GET / SET
    # =========================================================================

    def get(self, message: str, user_id: Optional[str] = None,
            context: Optional[str] = None) -> Optional[str]:
        """Get cached response if available and not expired."""
        query_hash = self._hash_query(message, user_id, context)

        with self._lock:
            if query_hash in self.cache:
                entry = self.cache[query_hash]
                age = time.time() - entry["timestamp"]

                if age > self.ttl:
                    del self.cache[query_hash]
                    self.stats["evictions"] += 1
                    self.stats["misses"] += 1
                    print(f"   💾 Cache MISS (expired after {age / 60:.1f} minutes)")
                    return None

                entry["hit_count"] += 1
                self.stats["hits"] += 1
                self.stats["total_saved_calls"] += 1

                total = self.stats["hits"] + self.stats["misses"]
                hit_rate = self.stats["hits"] / total * 100
                print(f"   ✅ Cache HIT! (hit rate: {hit_rate:.1f}%, reused {entry['hit_count']}x)")
                return entry["response"]

            self.stats["misses"] += 1
            print(f"   💾 Cache MISS (new query)")
            return None

    def set(self, message: str, response: str, user_id: Optional[str] = None,
            context: Optional[str] = None):
        """Store response in cache and persist to disk."""
        query_hash = self._hash_query(message, user_id, context)

        with self._lock:
            # Evict oldest if full
            if len(self.cache) >= self.max_entries and query_hash not in self.cache:
                oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k]["timestamp"])
                del self.cache[oldest_key]
                self.stats["evictions"] += 1
                print(f"   ⚠️  Cache full — evicted oldest entry")

            preview = message[:50] + ("..." if len(message) > 50 else "")
            self.cache[query_hash] = {
                "response": response,
                "timestamp": time.time(),
                "hit_count": 0,
                "query_preview": preview
            }

            print(f"   💾 Cached response ({len(self.cache)}/{self.max_entries} entries)")
            self._save_to_disk()

    # =========================================================================
    # MAINTENANCE
    # =========================================================================

    def clear_expired(self):
        """Remove all expired entries."""
        now = time.time()
        expired_keys = [k for k, v in self.cache.items() if now - v["timestamp"] > self.ttl]
        for key in expired_keys:
            del self.cache[key]
            self.stats["evictions"] += 1
        if expired_keys:
            print(f"   🧹 Cleared {len(expired_keys)} expired cache entries")
            self._save_to_disk()
        return len(expired_keys)

    def clear_all(self):
        """Clear entire cache."""
        count = len(self.cache)
        self.cache.clear()
        self._save_to_disk()
        print(f"   🧹 Cleared all {count} cache entries")

    # =========================================================================
    # STATS
    # =========================================================================

    def get_stats(self) -> Dict:
        """Get cache statistics."""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_rate = (self.stats["hits"] / total_requests * 100) if total_requests > 0 else 0
        efficiency = (self.stats["total_saved_calls"] / total_requests * 100) if total_requests > 0 else 0

        return {
            "total_entries": len(self.cache),
            "max_entries": self.max_entries,
            "total_requests": total_requests,
            "cache_hits": self.stats["hits"],
            "cache_misses": self.stats["misses"],
            "hit_rate": f"{hit_rate:.1f}%",
            "api_calls_saved": self.stats["total_saved_calls"],
            "efficiency": f"{efficiency:.1f}%",
            "evictions": self.stats["evictions"],
            "ttl_seconds": self.ttl,
            "persistent": True
        }

    def get_popular_queries(self, top_n: int = 5) -> List[Dict]:
        """Get most frequently cached queries."""
        sorted_entries = sorted(
            self.cache.items(),
            key=lambda x: x[1]["hit_count"],
            reverse=True
        )[:top_n]

        return [
            {
                "query": entry["query_preview"],
                "hits": entry["hit_count"],
                "age_minutes": (time.time() - entry["timestamp"]) / 60
            }
            for _, entry in sorted_entries
        ]