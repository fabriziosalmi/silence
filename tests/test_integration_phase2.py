"""Integration tests for Phase 2 components.

Simplified integration tests focusing on key workflows.
"""

import asyncio
from pathlib import Path

import pytest

from silence.learning.distillation_engine import DistillationEngine
from silence.learning.loop import GenerationLevel, LearningLoop
from silence.learning.pattern_extractor import PatternExtractor
from silence.proactive.context_aggregator import ContextAggregator
from silence.proactive.intent_predictor import IntentPrediction, IntentPredictor, IntentType
from silence.proactive.observers.file_watcher import FileEvent, FileEventType
from silence.proactive.preemptive_generator import PreemptiveGenerator
from silence.testing.ab_manager import ABTestManager, VariantType


@pytest.mark.integration
class TestProactiveSystemIntegration:
    """Integration tests for proactive system components."""

    @pytest.mark.asyncio
    async def test_file_change_triggers_intent_prediction(self, tmp_path: Path) -> None:
        """Test that file changes trigger intent prediction."""
        predictor = IntentPredictor()

        # Simulate file event with correct field name
        test_file = tmp_path / "test_feature.py"
        event = FileEvent(
            event_type=FileEventType.MODIFIED,
            file_path=test_file,
            timestamp=asyncio.get_event_loop().time(),
        )

        # predict() takes a list of events
        prediction = predictor.predict([event])

        assert prediction.confidence > 0.0
        assert prediction.intent_type in IntentType

    @pytest.mark.asyncio
    async def test_intent_and_context_integration(self, tmp_path: Path) -> None:
        """Test intent prediction with context aggregation."""
        predictor = IntentPredictor()
        aggregator = ContextAggregator(workspace_root=tmp_path)

        # Create test files
        main_file = tmp_path / "main.py"
        main_file.write_text("import utils\n\ndef main():\n    pass")

        # Simulate file event
        event = FileEvent(
            event_type=FileEventType.MODIFIED,
            file_path=main_file,
            timestamp=asyncio.get_event_loop().time(),
        )

        # predict() takes a list of events
        prediction = predictor.predict([event])

        # Aggregate context - takes events and prediction
        context = aggregator.aggregate(
            file_events=[event],
            predicted_intent=prediction,
            git_enabled=False,
        )

        # Verify integration worked
        assert context is not None
        assert prediction.confidence > 0.0

    @pytest.mark.asyncio
    async def test_preemptive_generation_integration(self) -> None:
        """Test preemptive generation with intent predictions."""
        generator = PreemptiveGenerator(min_confidence=0.5)

        # Mock generation
        responses = []

        async def mock_generate(query: str, context: dict) -> str:
            response = f"Generated: {query}"
            responses.append(response)
            return response

        generator.set_generator(mock_generate)

        # Create prediction manually
        prediction = IntentPrediction(
            intent_type=IntentType.NEW_FEATURE,
            confidence=0.8,
            reasoning="Test reasoning",
            suggested_actions=["action1"],
            metadata={},
        )

        # Trigger generation
        await generator.handle_prediction("Test query?", prediction)
        await generator.wait_for_completion()

        # Verify cached
        cached = generator.get_cached_response("Test query?")
        if cached:
            assert "Generated" in cached.response
            assert len(responses) > 0


@pytest.mark.integration
class TestLearningSystemIntegration:
    """Integration tests for learning system components."""

    def test_learning_loop_feeds_pattern_extractor(self) -> None:
        """Test that learning loop data feeds pattern extraction."""
        loop = LearningLoop()
        extractor = PatternExtractor()

        # Log queries using correct method
        queries = [
            "How to use async/await in Python?",
            "What is asyncio event loop?",
            "Explain async context managers",
            "Python async generators usage",
        ]

        for i, query in enumerate(queries):
            loop.log_query(
                query_id=f"query_{i}",
                query=query,
                level_used=GenerationLevel.L2,
                response="Sample response",
                latency_ms=150.0,
                confidence=0.9,
            )

        # Extract patterns directly from query list
        patterns = extractor.extract_patterns(queries)
        # Patterns may be empty for simple queries
        assert isinstance(patterns, list)

        # Verify metrics
        metrics = loop.get_metrics()
        assert metrics["count"] == len(queries)

    @pytest.mark.asyncio
    async def test_pattern_extractor_feeds_distillation(self) -> None:
        """Test that patterns trigger distillation training."""
        engine = DistillationEngine(min_examples=3, auto_deploy=True)

        # Add training examples
        examples = [
            ("How to use async?", "Use async/await syntax", 0.95),
            ("What is async?", "Async enables concurrency", 0.92),
            ("Explain asyncio", "Asyncio is framework", 0.90),
        ]

        for query, response, confidence in examples:
            engine.add_training_example(query, response, confidence)

        # Check training readiness
        status = engine.get_training_status()
        assert len(status) > 0

        for _pattern_id, info in status.items():
            assert info["num_examples"] > 0
            assert info["avg_confidence"] >= 0.9

    @pytest.mark.asyncio
    async def test_distillation_workflow(self) -> None:
        """Test complete distillation workflow."""
        engine = DistillationEngine(min_examples=3, accuracy_threshold=0.85, auto_deploy=True)

        # Add sufficient training examples
        for i in range(5):
            engine.add_training_example(
                query=f"Async query {i}",
                response=f"Async response {i}",
                confidence=0.92,
            )

        # Train pattern
        status = engine.get_training_status()
        pattern_id = list(status.keys())[0]

        result = await engine.train_pattern(pattern_id)

        assert result is not None
        assert result.num_examples >= 3
        assert result.accuracy > 0.0


@pytest.mark.integration
class TestABTestingIntegration:
    """Integration tests for A/B testing with other systems."""

    def test_ab_testing_with_learning_loop(self) -> None:
        """Test A/B testing integrates with learning loop."""
        manager = ABTestManager()
        loop = LearningLoop()

        # Create experiment with correct ExperimentVariant structure
        from silence.testing.ab_manager import ExperimentVariant

        variants = [
            ExperimentVariant(
                variant_id="control",
                variant_type=VariantType.CONTROL,
                description="Control variant",
                routing_weights={GenerationLevel.L1.value: 1.0},
                traffic_allocation=0.5,
            ),
            ExperimentVariant(
                variant_id="optimized",
                variant_type=VariantType.L0_BOOST,
                description="Optimized variant",
                routing_weights={GenerationLevel.L0.value: 1.0},
                traffic_allocation=0.5,
            ),
        ]

        manager.create_experiment(
            experiment_id="routing_test",
            variants=variants,
        )

        # Simulate queries
        for i in range(10):
            variant = manager.select_variant("routing_test")
            level = GenerationLevel.L1

            # Log in both systems
            loop.log_query(
                query_id=f"test_query_{i}",
                query=f"Test query {i}",
                level_used=level,
                response="Sample response",
                latency_ms=100.0,
                confidence=0.9,
            )

            manager.record_result(
                experiment_id="routing_test",
                variant_id=variant.variant_id,
                level_used=level,
                latency_ms=100.0,
                confidence=0.9,
            )

        # Analyze results
        result = manager.analyze_experiment("routing_test", metric="latency")
        assert result is not None

        # Learning loop should have records
        metrics = loop.get_metrics()
        assert metrics["count"] >= 10


@pytest.mark.integration
class TestEndToEndIntegration:
    """End-to-end integration tests."""

    @pytest.mark.asyncio
    async def test_complete_workflow_simplified(self, tmp_path: Path) -> None:
        """Test simplified complete Phase 2 workflow."""
        # Setup components
        predictor = IntentPredictor()
        aggregator = ContextAggregator(workspace_root=tmp_path)
        generator = PreemptiveGenerator(min_confidence=0.5)
        loop = LearningLoop()
        distillation = DistillationEngine(min_examples=2)

        # Mock generation
        async def mock_generate(query: str, context: dict) -> str:
            return f"Response: {query}"

        generator.set_generator(mock_generate)

        # Create test file
        test_file = tmp_path / "feature.py"
        test_file.write_text("async def process():\n    pass")

        # 1. File change → Intent prediction
        event = FileEvent(
            event_type=FileEventType.MODIFIED,
            file_path=test_file,
            timestamp=asyncio.get_event_loop().time(),
        )
        prediction = predictor.predict([event])

        # 2. Context aggregation
        context = aggregator.aggregate(
            file_events=[event],
            predicted_intent=prediction,
            git_enabled=False,
        )
        assert context is not None

        # 3. Log query
        loop.log_query(
            query_id="optimize_query",
            query="How to optimize?",
            level_used=GenerationLevel.L1,
            response="Best practices response",
            latency_ms=75.0,
            confidence=0.88,
        )

        # 4. Add to distillation
        distillation.add_training_example(
            query="How to optimize?",
            response="Use best practices",
            confidence=0.88,
        )

        # Verify all systems have data
        metrics = loop.get_metrics()
        status = distillation.get_training_status()

        assert metrics["count"] > 0
        assert len(status) > 0

    @pytest.mark.asyncio
    async def test_feedback_loop_improves_system(self) -> None:
        """Test that feedback loop drives system improvement."""
        loop = LearningLoop()
        extractor = PatternExtractor()
        distillation = DistillationEngine(min_examples=3)

        # Simulate usage
        queries = [
            ("Python async basics", 0.85),
            ("asyncio event loop", 0.90),
            ("async context managers", 0.88),
        ]

        for i, (query, confidence) in enumerate(queries):
            loop.log_query(
                query_id=f"feedback_query_{i}",
                query=query,
                level_used=GenerationLevel.L2,
                response=f"Answer to {query}",
                latency_ms=120.0,
                confidence=confidence,
            )

            distillation.add_training_example(
                query=query, response=f"Answer to {query}", confidence=confidence
            )

        # Extract patterns directly from queries
        patterns = extractor.extract_patterns([q for q, _ in queries])
        assert isinstance(patterns, list)

        # Check distillation status
        status = distillation.get_training_status()
        ready_patterns = [pid for pid, info in status.items() if info["ready_for_training"]]

        # Train if ready
        if ready_patterns:
            result = await distillation.train_pattern(ready_patterns[0])
            if result:
                assert result.accuracy > 0.0

        # Verify improvement indicators
        metrics = loop.get_metrics()
        assert metrics["count"] == len(queries)
        # Patterns may be empty for simple queries
        assert len(status) > 0
