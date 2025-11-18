"""Preemptive generator for speculative query execution.

This module implements background generation triggered by IntentPredictor
signals, enabling instant responses for predicted queries through caching.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from silence.proactive.intent_predictor import IntentPrediction


@dataclass
class CachedResponse:
    """Cached preemptive response."""

    query: str
    response: str
    confidence: float
    generated_at: datetime
    context: dict[str, Any]
    hit_count: int = 0
    last_accessed: datetime | None = None


@dataclass
class GenerationTask:
    """Background generation task."""

    query: str  # Predicted query to generate
    prediction: IntentPrediction
    priority: float
    created_at: datetime
    status: str = "pending"  # pending, running, completed, failed


class PreemptiveGenerator:
    """Generate responses preemptively based on predicted user intent.

    Workflow:
    1. Receive predictions from IntentPredictor
    2. Queue high-confidence predictions for background generation
    3. Generate responses asynchronously
    4. Cache results for instant retrieval
    5. Expire stale cache entries
    """

    def __init__(
        self,
        min_confidence: float = 0.7,
        cache_ttl: int = 300,  # 5 minutes
        max_cache_size: int = 100,
        max_concurrent_tasks: int = 3,
    ) -> None:
        """Initialize preemptive generator.

        Args:
            min_confidence: Minimum prediction confidence to trigger generation
            cache_ttl: Cache time-to-live in seconds
            max_cache_size: Maximum number of cached responses
            max_concurrent_tasks: Maximum concurrent background tasks
        """
        self.min_confidence = min_confidence
        self.cache_ttl = cache_ttl
        self.max_cache_size = max_cache_size
        self.max_concurrent_tasks = max_concurrent_tasks

        # Storage
        self._cache: dict[str, CachedResponse] = {}
        self._task_queue: list[GenerationTask] = []
        self._active_tasks: set[asyncio.Task[None]] = set()
        self._generation_func: Any = None  # Set via set_generator

    def set_generator(self, func: Any) -> None:
        """Set the generation function to use for preemptive generation.

        Args:
            func: Async callable that takes (query, context) and returns response
        """
        self._generation_func = func

    async def handle_prediction(
        self, query: str, prediction: IntentPrediction
    ) -> None:
        """Handle a new intent prediction.

        Args:
            query: Predicted query to generate for
            prediction: Intent prediction from IntentPredictor
        """
        if prediction.confidence < self.min_confidence:
            return

        # Check if already cached
        if query in self._cache:
            return

        # Create generation task
        task = GenerationTask(
            query=query,
            prediction=prediction,
            priority=prediction.confidence,
            created_at=datetime.now(),
        )

        # Add to queue (sorted by priority)
        self._task_queue.append(task)
        self._task_queue.sort(key=lambda t: t.priority, reverse=True)

        # Start background generation if capacity available
        await self._process_queue()

    async def _process_queue(self) -> None:
        """Process pending tasks from queue."""
        while (
            len(self._active_tasks) < self.max_concurrent_tasks
            and self._task_queue
        ):
            task = self._task_queue.pop(0)
            task.status = "running"

            # Create background task
            bg_task = asyncio.create_task(self._generate_response(task))
            self._active_tasks.add(bg_task)
            bg_task.add_done_callback(self._active_tasks.discard)

    async def _generate_response(self, task: GenerationTask) -> None:
        """Generate response for a task.

        Args:
            task: Generation task
        """
        try:
            if self._generation_func is None:
                task.status = "failed"
                return

            # Generate response
            context = {
                "confidence": task.prediction.confidence,
                "intent_type": task.prediction.intent_type.value,
                "timestamp": datetime.now().isoformat(),
            }

            response = await self._generation_func(task.query, context)

            # Cache response
            self._add_to_cache(
                CachedResponse(
                    query=task.query,
                    response=response,
                    confidence=task.prediction.confidence,
                    generated_at=datetime.now(),
                    context=context,
                )
            )

            task.status = "completed"

        except Exception:
            task.status = "failed"

    def _add_to_cache(self, response: CachedResponse) -> None:
        """Add response to cache with size management.

        Args:
            response: Response to cache
        """
        # Evict least recently used if at capacity
        if len(self._cache) >= self.max_cache_size:
            # Find entry with oldest access time (or generation time if never accessed)
            oldest_key = min(
                self._cache.keys(),
                key=lambda k: (
                    self._cache[k].last_accessed
                    if self._cache[k].last_accessed is not None
                    else self._cache[k].generated_at
                ),
            )
            del self._cache[oldest_key]

        self._cache[response.query] = response

    def get_cached_response(self, query: str) -> CachedResponse | None:
        """Get cached response for a query.

        Args:
            query: User query

        Returns:
            Cached response if available and valid, None otherwise
        """
        if query not in self._cache:
            return None

        cached = self._cache[query]

        # Check expiration
        age = datetime.now() - cached.generated_at
        if age.total_seconds() > self.cache_ttl:
            del self._cache[query]
            return None

        # Update access tracking
        cached.hit_count += 1
        cached.last_accessed = datetime.now()

        return cached

    def clear_cache(self, query: str | None = None) -> None:
        """Clear cache entries.

        Args:
            query: Specific query to clear, or None to clear all
        """
        if query is None:
            self._cache.clear()
        elif query in self._cache:
            del self._cache[query]

    def cleanup_expired(self) -> int:
        """Remove expired cache entries.

        Returns:
            Number of entries removed
        """
        now = datetime.now()
        expired_keys = [
            key
            for key, cached in self._cache.items()
            if (now - cached.generated_at).total_seconds() > self.cache_ttl
        ]

        for key in expired_keys:
            del self._cache[key]

        return len(expired_keys)

    def get_cache_stats(self) -> dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache metrics
        """
        if not self._cache:
            return {
                "size": 0,
                "max_size": self.max_cache_size,
                "hit_rate": 0.0,
                "avg_age_seconds": 0.0,
                "total_hits": 0,
            }

        total_hits = sum(c.hit_count for c in self._cache.values())
        total_accesses = len(self._cache) + total_hits
        hit_rate = total_hits / total_accesses if total_accesses > 0 else 0.0

        now = datetime.now()
        ages = [
            (now - c.generated_at).total_seconds()
            for c in self._cache.values()
        ]
        avg_age = sum(ages) / len(ages) if ages else 0.0

        return {
            "size": len(self._cache),
            "max_size": self.max_cache_size,
            "hit_rate": hit_rate,
            "avg_age_seconds": avg_age,
            "total_hits": total_hits,
        }

    def get_task_stats(self) -> dict[str, Any]:
        """Get task queue statistics.

        Returns:
            Dictionary with task metrics
        """
        return {
            "queued": len(self._task_queue),
            "active": len(self._active_tasks),
            "max_concurrent": self.max_concurrent_tasks,
        }

    async def wait_for_completion(self) -> None:
        """Wait for all active tasks to complete."""
        if self._active_tasks:
            await asyncio.gather(*self._active_tasks, return_exceptions=True)

    def get_all_cached_queries(self) -> list[str]:
        """Get all cached query strings.

        Returns:
            List of cached query strings
        """
        return list(self._cache.keys())
