"""Rate limiter for resource protection.

Implements token bucket algorithm for rate limiting.
"""

import logging
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RateLimitConfig:
    """Rate limiter configuration."""

    requests_per_second: float = 100.0  # Max requests per second
    burst_size: int = 10  # Max burst beyond rate
    per_key: bool = False  # Separate limits per key


class RateLimiter:
    """Token bucket rate limiter."""

    def __init__(self, config: Optional[RateLimitConfig] = None):
        """Initialize rate limiter.

        Args:
            config: Rate limiter configuration
        """
        self.config = config or RateLimitConfig()
        self._tokens: dict[str, float] = {}
        self._last_update: dict[str, float] = {}
        self._total_requests = 0
        self._blocked_requests = 0

        logger.info(
            f"Initialized RateLimiter "
            f"(rate={self.config.requests_per_second}/s, "
            f"burst={self.config.burst_size})"
        )

    def acquire(self, key: str = "default", tokens: float = 1.0) -> bool:
        """Try to acquire tokens from bucket.

        Args:
            key: Rate limit key (for per-key limiting)
            tokens: Number of tokens to acquire

        Returns:
            True if acquired, False if rate limited

        Raises:
            RateLimitExceeded: If rate limit exceeded
        """
        self._total_requests += 1

        if not self.config.per_key:
            key = "global"

        # Initialize bucket if needed
        if key not in self._tokens:
            self._tokens[key] = float(self.config.burst_size)
            self._last_update[key] = time.time()

        # Refill tokens based on elapsed time
        now = time.time()
        elapsed = now - self._last_update[key]
        refill = elapsed * self.config.requests_per_second

        self._tokens[key] = min(
            self._tokens[key] + refill,
            float(self.config.burst_size),
        )
        self._last_update[key] = now

        # Try to consume tokens
        if self._tokens[key] >= tokens:
            self._tokens[key] -= tokens
            return True
        else:
            self._blocked_requests += 1
            raise RateLimitExceeded(
                f"Rate limit exceeded for key '{key}' "
                f"(rate={self.config.requests_per_second}/s)"
            )

    def wait_and_acquire(
        self,
        key: str = "default",
        tokens: float = 1.0,
        timeout: Optional[float] = None,
    ) -> bool:
        """Wait until tokens available, then acquire.

        Args:
            key: Rate limit key
            tokens: Number of tokens to acquire
            timeout: Max wait time in seconds (None = wait forever)

        Returns:
            True if acquired, False if timeout

        Raises:
            RateLimitExceeded: If timeout reached
        """
        start_time = time.time()

        while True:
            try:
                return self.acquire(key, tokens)
            except RateLimitExceeded:
                if timeout and (time.time() - start_time) >= timeout:
                    raise

                # Wait a bit before retrying
                time.sleep(0.01)  # 10ms

    def reset(self, key: Optional[str] = None) -> None:
        """Reset rate limiter state.

        Args:
            key: Specific key to reset (None = reset all)
        """
        if key:
            self._tokens.pop(key, None)
            self._last_update.pop(key, None)
        else:
            self._tokens.clear()
            self._last_update.clear()
            self._total_requests = 0
            self._blocked_requests = 0

        logger.info(f"Reset rate limiter{f' for key {key}' if key else ''}")

    def get_stats(self) -> dict:
        """Get rate limiter statistics."""
        blocked_rate = (
            self._blocked_requests / self._total_requests
            if self._total_requests > 0
            else 0.0
        )

        return {
            "total_requests": self._total_requests,
            "blocked_requests": self._blocked_requests,
            "blocked_rate": blocked_rate,
            "active_keys": len(self._tokens),
        }


class RateLimitExceeded(Exception):
    """Exception raised when rate limit is exceeded."""

    pass
