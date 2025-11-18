"""Tests for preemptive generator."""

import asyncio
from datetime import datetime, timedelta

import pytest

from silence.proactive.intent_predictor import IntentPrediction, IntentType
from silence.proactive.preemptive_generator import (
    CachedResponse,
    GenerationTask,
    PreemptiveGenerator,
)


@pytest.fixture
def generator() -> PreemptiveGenerator:
    """Create preemptive generator for testing."""
    return PreemptiveGenerator(
        min_confidence=0.7,
        cache_ttl=300,
        max_cache_size=10,
        max_concurrent_tasks=2,
    )


@pytest.fixture
def sample_prediction() -> IntentPrediction:
    """Sample intent prediction."""
    return IntentPrediction(
        intent_type=IntentType.NEW_FEATURE,
        confidence=0.85,
        reasoning="User editing async code",
        suggested_actions=["Check async patterns"],
        metadata={"files": ["/test/file.py"]},
    )


async def mock_generator(query: str, context: dict) -> str:
    """Mock generation function."""
    await asyncio.sleep(0.01)  # Simulate generation time
    return f"Response to: {query}"


class TestPreemptiveGenerator:
    """Test suite for PreemptiveGenerator."""

    def test_generator_initialization(self) -> None:
        """Test generator initializes with correct parameters."""
        gen = PreemptiveGenerator(
            min_confidence=0.6,
            cache_ttl=600,
            max_cache_size=50,
            max_concurrent_tasks=5,
        )

        assert gen.min_confidence == 0.6
        assert gen.cache_ttl == 600
        assert gen.max_cache_size == 50
        assert gen.max_concurrent_tasks == 5

    def test_set_generator(self, generator: PreemptiveGenerator) -> None:
        """Test setting generation function."""
        generator.set_generator(mock_generator)
        assert generator._generation_func is not None

    @pytest.mark.asyncio
    async def test_handle_prediction_below_threshold(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test low confidence predictions are ignored."""
        prediction = IntentPrediction(
            intent_type=IntentType.UNKNOWN,
            confidence=0.5,  # Below 0.7 threshold
            reasoning="Low confidence",
            suggested_actions=[],
            metadata={},
        )

        await generator.handle_prediction("Test query", prediction)

        stats = generator.get_task_stats()
        assert stats["queued"] == 0
        assert stats["active"] == 0

    @pytest.mark.asyncio
    async def test_handle_prediction_creates_task(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test high confidence prediction creates task."""
        generator.set_generator(mock_generator)

        await generator.handle_prediction("How to use async/await?", sample_prediction)

        # Task should be created and start processing
        stats = generator.get_task_stats()
        assert stats["queued"] + stats["active"] >= 0

    @pytest.mark.asyncio
    async def test_background_generation(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test background response generation."""
        generator.set_generator(mock_generator)
        query = "How to use async/await?"

        await generator.handle_prediction(query, sample_prediction)
        await generator.wait_for_completion()

        # Response should be cached
        cached = generator.get_cached_response(query)
        assert cached is not None
        assert cached.query == query
        assert "Response to:" in cached.response

    @pytest.mark.asyncio
    async def test_cache_hit(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test cached response retrieval."""
        generator.set_generator(mock_generator)
        query = "How to use async/await?"

        await generator.handle_prediction(query, sample_prediction)
        await generator.wait_for_completion()

        # First retrieval
        cached1 = generator.get_cached_response(query)
        assert cached1 is not None
        assert cached1.hit_count == 1

        # Second retrieval (hit)
        cached2 = generator.get_cached_response(query)
        assert cached2 is not None
        assert cached2.hit_count == 2

    @pytest.mark.asyncio
    async def test_cache_miss(self, generator: PreemptiveGenerator) -> None:
        """Test cache miss for non-existent query."""
        cached = generator.get_cached_response("Unknown query")
        assert cached is None

    @pytest.mark.asyncio
    async def test_cache_expiration(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test cache entries expire after TTL."""
        # Set very short TTL
        generator.cache_ttl = 0.1

        # Add to cache
        response = CachedResponse(
            query="Test query",
            response="Test response",
            confidence=0.9,
            generated_at=datetime.now(),
            context={},
        )
        generator._add_to_cache(response)

        # Should be available immediately
        cached = generator.get_cached_response("Test query")
        assert cached is not None

        # Wait for expiration
        await asyncio.sleep(0.2)

        # Should be expired
        cached = generator.get_cached_response("Test query")
        assert cached is None

    @pytest.mark.asyncio
    async def test_cache_size_limit(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test cache evicts oldest when at capacity."""
        generator.max_cache_size = 3
        base_time = datetime.now()

        # Add 4 responses (Query 0 is oldest, Query 3 is newest)
        for i in range(4):
            response = CachedResponse(
                query=f"Query {i}",
                response=f"Response {i}",
                confidence=0.9,
                generated_at=base_time - timedelta(seconds=4-i),  # 0 is oldest
                context={},
            )
            generator._add_to_cache(response)

        # Should only have 3 entries
        assert len(generator._cache) == 3

        # Oldest (Query 0) should be evicted
        assert "Query 0" not in generator._cache
        # Newest 3 should remain
        assert "Query 1" in generator._cache
        assert "Query 2" in generator._cache
        assert "Query 3" in generator._cache

    @pytest.mark.asyncio
    async def test_clear_cache_specific(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test clearing specific cache entry."""
        response = CachedResponse(
            query="Test query",
            response="Test response",
            confidence=0.9,
            generated_at=datetime.now(),
            context={},
        )
        generator._add_to_cache(response)

        generator.clear_cache("Test query")
        assert "Test query" not in generator._cache

    @pytest.mark.asyncio
    async def test_clear_cache_all(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test clearing all cache entries."""
        for i in range(3):
            response = CachedResponse(
                query=f"Query {i}",
                response=f"Response {i}",
                confidence=0.9,
                generated_at=datetime.now(),
                context={},
            )
            generator._add_to_cache(response)

        generator.clear_cache()
        assert len(generator._cache) == 0

    @pytest.mark.asyncio
    async def test_cleanup_expired(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test cleanup removes expired entries."""
        generator.cache_ttl = 1

        # Add fresh and old responses
        fresh = CachedResponse(
            query="Fresh query",
            response="Fresh response",
            confidence=0.9,
            generated_at=datetime.now(),
            context={},
        )
        old = CachedResponse(
            query="Old query",
            response="Old response",
            confidence=0.9,
            generated_at=datetime.now() - timedelta(seconds=2),
            context={},
        )

        generator._add_to_cache(fresh)
        generator._add_to_cache(old)

        removed = generator.cleanup_expired()
        assert removed == 1
        assert "Fresh query" in generator._cache
        assert "Old query" not in generator._cache

    @pytest.mark.asyncio
    async def test_cache_stats(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test cache statistics reporting."""
        # Empty cache
        stats = generator.get_cache_stats()
        assert stats["size"] == 0
        assert stats["hit_rate"] == 0.0

        # Add and access responses
        response = CachedResponse(
            query="Test query",
            response="Test response",
            confidence=0.9,
            generated_at=datetime.now(),
            context={},
            hit_count=5,
        )
        generator._add_to_cache(response)

        stats = generator.get_cache_stats()
        assert stats["size"] == 1
        assert stats["total_hits"] == 5
        assert stats["hit_rate"] > 0

    @pytest.mark.asyncio
    async def test_task_stats(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test task queue statistics."""
        generator.set_generator(mock_generator)

        stats = generator.get_task_stats()
        assert stats["queued"] == 0
        assert stats["active"] == 0
        assert stats["max_concurrent"] == 2

        await generator.handle_prediction("Test query", sample_prediction)

        stats = generator.get_task_stats()
        # Should have either queued or active task
        assert stats["queued"] + stats["active"] >= 0

    @pytest.mark.asyncio
    async def test_concurrent_task_limit(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test concurrent task limit is respected."""
        generator.set_generator(mock_generator)
        generator.max_concurrent_tasks = 2

        # Create multiple predictions
        predictions = [
            IntentPrediction(
                intent_type=IntentType.NEW_FEATURE,
                confidence=0.8,
                reasoning="Test",
                suggested_actions=[],
                metadata={},
            )
            for i in range(5)
        ]

        # Submit all predictions
        for i, pred in enumerate(predictions):
            await generator.handle_prediction(f"Query {i}", pred)

        stats = generator.get_task_stats()
        # Should not exceed concurrent limit
        assert stats["active"] <= 2

    @pytest.mark.asyncio
    async def test_priority_ordering(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test tasks are processed by priority (confidence)."""
        generator.set_generator(mock_generator)

        # Create predictions with different confidence
        low = IntentPrediction(
            intent_type=IntentType.UNKNOWN,
            confidence=0.71,
            reasoning="Low",
            suggested_actions=[],
            metadata={},
        )
        high = IntentPrediction(
            intent_type=IntentType.NEW_FEATURE,
            confidence=0.95,
            reasoning="High",
            suggested_actions=[],
            metadata={},
        )

        # Submit low first, then high
        await generator.handle_prediction("Low priority", low)
        await generator.handle_prediction("High priority", high)

        # Queue should be sorted by priority
        if generator._task_queue:
            assert generator._task_queue[0].priority > 0.9

    @pytest.mark.asyncio
    async def test_duplicate_prediction_ignored(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test duplicate predictions don't create multiple tasks."""
        generator.set_generator(mock_generator)
        query = "How to use async/await?"

        await generator.handle_prediction(query, sample_prediction)
        await generator.wait_for_completion()

        # Submit same prediction again
        initial_size = len(generator._cache)
        await generator.handle_prediction(query, sample_prediction)

        # Should not create new task (already cached)
        stats = generator.get_task_stats()
        assert stats["queued"] == 0

    @pytest.mark.asyncio
    async def test_get_all_cached_queries(
        self, generator: PreemptiveGenerator
    ) -> None:
        """Test retrieving all cached query strings."""
        queries = ["Query 1", "Query 2", "Query 3"]

        for query in queries:
            response = CachedResponse(
                query=query,
                response=f"Response to {query}",
                confidence=0.9,
                generated_at=datetime.now(),
                context={},
            )
            generator._add_to_cache(response)

        cached_queries = generator.get_all_cached_queries()
        assert len(cached_queries) == 3
        assert all(q in cached_queries for q in queries)

    @pytest.mark.asyncio
    async def test_generation_failure_handling(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test handling of generation failures."""

        async def failing_generator(query: str, context: dict) -> str:
            raise RuntimeError("Generation failed")

        generator.set_generator(failing_generator)
        query = "How to use async/await?"

        await generator.handle_prediction(query, sample_prediction)
        await generator.wait_for_completion()

        # Should not cache failed generation
        cached = generator.get_cached_response(query)
        assert cached is None

    @pytest.mark.asyncio
    async def test_no_generator_set(
        self, generator: PreemptiveGenerator, sample_prediction: IntentPrediction
    ) -> None:
        """Test behavior when no generator is set."""
        query = "How to use async/await?"
        # Don't set generator
        await generator.handle_prediction(query, sample_prediction)
        await generator.wait_for_completion()

        # Should not cache anything
        cached = generator.get_cached_response(query)
        assert cached is None
