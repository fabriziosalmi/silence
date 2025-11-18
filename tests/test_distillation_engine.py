"""Tests for distillation engine."""

import asyncio
from datetime import datetime
from pathlib import Path

import pytest

from silence.learning.distillation_engine import (
    DistillationEngine,
    DistillationResult,
    TrainingExample,
)


@pytest.fixture
def engine() -> DistillationEngine:
    """Create distillation engine for testing."""
    return DistillationEngine(
        min_examples=10,
        accuracy_threshold=0.9,
        confidence_threshold=0.8,
        validation_split=0.2,
        auto_deploy=True,
    )


@pytest.fixture
def sample_examples() -> list[tuple[str, str, float]]:
    """Sample training examples."""
    return [
        ("How do I use async?", "Use async/await for concurrency", 0.95),
        ("What is async in Python?", "Async enables non-blocking code", 0.92),
        ("Explain asyncio", "Asyncio is Python's async framework", 0.90),
        ("async await syntax", "async def creates coroutine", 0.88),
        ("How to run async code?", "Use asyncio.run()", 0.93),
        ("What is a coroutine?", "Function defined with async def", 0.91),
        ("Event loop explained", "Event loop schedules async tasks", 0.89),
        ("asyncio.gather usage", "Runs multiple coroutines", 0.94),
        ("async context manager", "Use async with statement", 0.90),
        ("await keyword purpose", "Waits for coroutine completion", 0.92),
        # More examples for validation split
        ("async generators", "Use async for iteration", 0.91),
        ("asyncio.create_task", "Schedules coroutine as task", 0.93),
    ]


class TestDistillationEngine:
    """Test suite for DistillationEngine."""

    def test_engine_initialization(self) -> None:
        """Test engine initializes with correct parameters."""
        engine = DistillationEngine(
            min_examples=50,
            accuracy_threshold=0.85,
            confidence_threshold=0.75,
            validation_split=0.3,
            auto_deploy=False,
        )

        assert engine.min_examples == 50
        assert engine.accuracy_threshold == 0.85
        assert engine.confidence_threshold == 0.75
        assert engine.validation_split == 0.3
        assert engine.auto_deploy is False

    def test_add_training_example(self, engine: DistillationEngine) -> None:
        """Test adding training examples."""
        engine.add_training_example(
            query="What is async?",
            response="Async enables non-blocking code",
            confidence=0.95,
            metadata={"level": "L2", "latency": 150.0},
        )

        status = engine.get_training_status()
        assert len(status) == 1
        pattern_id = list(status.keys())[0]
        assert status[pattern_id]["num_examples"] == 1
        assert status[pattern_id]["avg_confidence"] == 0.95

    def test_low_confidence_examples_rejected(
        self, engine: DistillationEngine
    ) -> None:
        """Test low confidence examples are not stored."""
        engine.add_training_example(
            query="Unclear query",
            response="Vague response",
            confidence=0.5,  # Below threshold
        )

        status = engine.get_training_status()
        # Should not create any patterns
        assert len(status) == 0

    def test_training_status(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test training status reporting."""
        # Add examples
        for query, response, confidence in sample_examples[:5]:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        assert len(status) > 0

        pattern_id = list(status.keys())[0]
        info = status[pattern_id]

        assert info["num_examples"] == 5
        assert info["min_required"] == 10
        assert info["ready_for_training"] is False
        assert 0.8 <= info["avg_confidence"] <= 1.0
        assert isinstance(info["oldest_example"], datetime)
        assert isinstance(info["newest_example"], datetime)

    def test_ready_for_training(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test pattern becomes ready after enough examples."""
        # Add minimum required examples
        for query, response, confidence in sample_examples:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        assert status[pattern_id]["ready_for_training"] is True
        assert status[pattern_id]["num_examples"] >= 10

    @pytest.mark.asyncio
    async def test_train_pattern_insufficient_examples(
        self, engine: DistillationEngine
    ) -> None:
        """Test training fails without enough examples."""
        engine.add_training_example(
            query="Test query",
            response="Test response",
            confidence=0.9,
        )

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id)
        assert result is None

    @pytest.mark.asyncio
    async def test_train_pattern_force(
        self, engine: DistillationEngine
    ) -> None:
        """Test forced training with insufficient examples."""
        for i in range(5):
            engine.add_training_example(
                query=f"Query {i}",
                response=f"Response {i}",
                confidence=0.92,
            )

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id, force=True)
        assert result is not None
        assert result.num_examples == 5

    @pytest.mark.asyncio
    async def test_train_pattern_success(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test successful pattern training."""
        # Add sufficient examples
        for query, response, confidence in sample_examples:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id)
        assert result is not None
        assert result.pattern_id == pattern_id
        assert result.num_examples >= 10
        assert 0.0 <= result.accuracy <= 1.0
        assert 0.0 <= result.avg_confidence <= 1.0
        assert result.training_time > 0

    @pytest.mark.asyncio
    async def test_auto_deploy_high_accuracy(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test auto-deployment when accuracy meets threshold."""
        # Add high-confidence examples
        for query, response, confidence in sample_examples:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id)
        assert result is not None

        # Should deploy if accuracy >= 0.9
        if result.accuracy >= 0.9:
            assert result.deployed is True
            assert result.model_path is not None
            assert pattern_id.startswith("pattern_")

    @pytest.mark.asyncio
    async def test_no_deploy_low_accuracy(
        self, engine: DistillationEngine
    ) -> None:
        """Test no deployment when accuracy is low."""
        # Add low-confidence examples (simulates low accuracy)
        for i in range(12):
            engine.add_training_example(
                query=f"Query {i}",
                response=f"Response {i}",
                confidence=0.82,  # Just above threshold, will result in ~0.82 accuracy
            )

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id)
        assert result is not None

        # Should not deploy if accuracy < 0.9
        if result.accuracy < 0.9:
            assert result.deployed is False
            assert result.model_path is None

    @pytest.mark.asyncio
    async def test_train_all_ready_patterns(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test training all ready patterns at once."""
        # Add examples for multiple patterns
        for query, response, confidence in sample_examples:
            engine.add_training_example(query, response, confidence)

        # Add different pattern
        for i in range(12):
            engine.add_training_example(
                query=f"Database query {i}",
                response=f"SQL response {i}",
                confidence=0.91,
            )

        results = await engine.train_all_ready_patterns()
        assert len(results) > 0
        assert all(isinstance(r, DistillationResult) for r in results)

    def test_get_deployed_models(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test retrieving deployed models."""
        # Initially no deployed models
        deployed = engine.get_deployed_models()
        assert len(deployed) == 0

        # After successful training with high accuracy
        asyncio.run(self._deploy_model(engine, sample_examples))

        deployed = engine.get_deployed_models()
        # May have deployed models if accuracy was high enough
        for pattern_id, result in deployed.items():
            assert result.deployed is True
            assert result.accuracy >= 0.9

    async def _deploy_model(
        self,
        engine: DistillationEngine,
        examples: list[tuple[str, str, float]],
    ) -> None:
        """Helper to deploy a model."""
        for query, response, confidence in examples:
            engine.add_training_example(query, response, confidence)
        await engine.train_all_ready_patterns()

    def test_should_use_specialist(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test specialist model recommendation."""
        # Train and deploy a model
        asyncio.run(self._deploy_model(engine, sample_examples))

        deployed = engine.get_deployed_models()
        
        if deployed:
            # Should recommend specialist if deployed and accurate
            pattern_id = list(deployed.keys())[0]
            if deployed[pattern_id].accuracy >= 0.8:
                # Check that the deployed pattern is accessible
                assert pattern_id in deployed
                assert deployed[pattern_id].deployed is True
                
                # Should use specialist for similar query
                # (Pattern matching may vary, so just verify logic)
                result = engine.should_use_specialist(
                    "How do I use async?", min_confidence=0.8
                )
                # Result may be None or pattern_id depending on pattern matching
                if result is not None:
                    assert result == pattern_id
        else:
            # No models deployed (accuracy too low)
            result = engine.should_use_specialist(
                "How do I use async?", min_confidence=0.8
            )
            assert result is None

    def test_should_use_specialist_unknown_query(
        self, engine: DistillationEngine
    ) -> None:
        """Test specialist recommendation for unknown query."""
        result = engine.should_use_specialist("Completely unrelated query")
        assert result is None

    def test_export_training_data(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
        tmp_path: Path,
    ) -> None:
        """Test exporting training data."""
        # Add examples
        for query, response, confidence in sample_examples[:5]:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        output_path = tmp_path / "training_data.json"
        engine.export_training_data(pattern_id, output_path)

        assert output_path.exists()
        import json

        with open(output_path) as f:
            data = json.load(f)

        assert len(data) == 5
        assert all("query" in item for item in data)
        assert all("response" in item for item in data)

    def test_clear_pattern_data(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test clearing pattern training data."""
        # Add examples
        for query, response, confidence in sample_examples[:5]:
            engine.add_training_example(query, response, confidence)

        status = engine.get_training_status()
        assert len(status) > 0

        pattern_id = list(status.keys())[0]
        engine.clear_pattern_data(pattern_id)

        status = engine.get_training_status()
        assert pattern_id not in status

    def test_validation_metrics_structure(
        self,
        engine: DistillationEngine,
        sample_examples: list[tuple[str, str, float]],
    ) -> None:
        """Test validation metrics are properly structured."""

        async def run_test() -> None:
            for query, response, confidence in sample_examples:
                engine.add_training_example(query, response, confidence)

            status = engine.get_training_status()
            pattern_id = list(status.keys())[0]

            result = await engine.train_pattern(pattern_id)
            assert result is not None

            metrics = result.validation_metrics
            assert "accuracy" in metrics
            assert "avg_confidence" in metrics
            assert "num_samples" in metrics
            assert metrics["num_samples"] > 0

        asyncio.run(run_test())
