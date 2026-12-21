"""Caching mechanism for NSE India MCP Server"""

import json
import hashlib
import time
from typing import Optional, Any, Dict, TypeVar, Type
from datetime import datetime
from dataclasses import dataclass
from functools import wraps
import threading

T = TypeVar("T")


@dataclass
class CacheEntry:
    """Cache entry with TTL support"""
    data: Any
    timestamp: float
    ttl: float
    
    @property
    def is_valid(self) -> bool:
        """Check if cache entry is still valid"""
        return (time.time() - self.timestamp) < self.ttl
    
    @property
    def time_remaining(self) -> float:
        """Get remaining time in seconds"""
        remaining = self.ttl - (time.time() - self.timestamp)
        return max(0, remaining)


class Cache:
    """Thread-safe cache implementation"""
    
    def __init__(self, default_ttl: float = 60.0):
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._default_ttl = default_ttl
    
    def _generate_key(self, key: str) -> str:
        """Generate cache key from input"""
        return hashlib.md5(key.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        with self._lock:
            entry = self._cache.get(key)
            if entry and entry.is_valid:
                return entry.data
            return None
    
    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Set value in cache"""
        with self._lock:
            self._cache[key] = CacheEntry(
                data=value,
                timestamp=time.time(),
                ttl=ttl or self._default_ttl
            )
    
    def delete(self, key: str) -> bool:
        """Delete key from cache"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self._lock:
            self._cache.clear()
    
    def cleanup(self) -> int:
        """Remove expired entries"""
        with self._lock:
            expired = [
                key for key, entry in self._cache.items()
                if not entry.is_valid
            ]
            for key in expired:
                del self._cache[key]
            return len(expired)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            valid = sum(1 for e in self._cache.values() if e.is_valid)
            return {
                "total_entries": len(self._cache),
                "valid_entries": valid,
                "expired_entries": len(self._cache) - valid,
            }
    
    def __contains__(self, key: str) -> bool:
        """Check if key exists in cache"""
        with self._lock:
            entry = self._cache.get(key)
            return entry is not None and entry.is_valid


class RequestCache:
    """Specialized cache for API responses"""
    
    def __init__(self):
        self._response_cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
    
    def get_response(self, url: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """Get cached API response"""
        key = self._make_key(url, params)
        with self._lock:
            entry = self._response_cache.get(key)
            if entry and entry.is_valid:
                return entry.data
            return None
    
    def set_response(
        self,
        url: str,
        response: Dict,
        params: Optional[Dict] = None,
        ttl: float = 1.0
    ) -> None:
        """Cache API response"""
        key = self._make_key(url, params)
        with self._lock:
            # Option chains are ~500 KB each, so drop expired entries as we go
            self._response_cache = {k: e for k, e in self._response_cache.items() if e.is_valid}
            self._response_cache[key] = CacheEntry(
                data=response,
                timestamp=time.time(),
                ttl=ttl
            )
    
    def _make_key(self, url: str, params: Optional[Dict] = None) -> str:
        """Generate cache key"""
        key_data = url
        if params:
            key_data += json.dumps(params, sort_keys=True)
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def clear(self) -> None:
        """Clear all cached responses"""
        with self._lock:
            self._response_cache.clear()


# Global cache instances
data_cache = Cache(default_ttl=1.0)  # 1 second for real-time data
api_cache = RequestCache()  # For API responses
historical_cache = Cache(default_ttl=300.0)  # 5 minutes for historical data
fundamental_cache = Cache(default_ttl=3600.0)  # 1 hour for fundamental data
