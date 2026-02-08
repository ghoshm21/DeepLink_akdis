import time
import threading
from typing import Dict
from rich.console import Console

console = Console()

class RateLimit:
    def __init__(self, requests: int, period_seconds: float):
        self.requests = requests
        self.period_seconds = period_seconds

class RateLimiter:
    """
    Centralized Rate Limiter for API calls (Gemini, GDELT, etc.)
    Prevents 429 Errors by enforcing a strict 'requests per period' policy.
    Thread-safe.
    """
    
    LIMITS = {
        "default": RateLimit(1, 1.0),     # Default safety: 1 req/sec
        "gemini_free": RateLimit(10, 60), # 10 requests per minute (Safer for TPM limits)
        "gemini_paid": RateLimit(60, 60), # 60 requests per minute
        "gdelt": RateLimit(1, 5.0),       # 1 request per 5 seconds (Increased from 2.0)
        "duckduckgo": RateLimit(1, 1.0),  # 1 request per second
        "ollama": RateLimit(100, 1.0)     # Fast local inference
    }

    def __init__(self):
        self._last_request: Dict[str, float] = {}
        self._lock = threading.Lock()

    def acquire_sync(self, service: str) -> None:
        """
        Blocking call that waits until it's safe to make a request for the given service.
        """
        limit = self.LIMITS.get(service, self.LIMITS["default"])
        min_interval = limit.period_seconds / limit.requests
        
        with self._lock:
            last = self._last_request.get(service, 0)
            now = time.time()
            elapsed = now - last
            
            if elapsed < min_interval:
                wait_time = min_interval - elapsed
                if wait_time > 1.0:
                    console.print(f"[dim]⏳ Rate Limit ({service}): waiting {wait_time:.2f}s...[/dim]")
                time.sleep(wait_time)
                # Update time after sleep to reflect the actual moment of execution
                self._last_request[service] = time.time()
            else:
                self._last_request[service] = now

# Global instance
rate_limiter = RateLimiter()
