"""Tests for LearningLoop component."""

import time
from pathlib import Path

import pytest

from silence.core.silence_engine import SilenceType
from silence.learning.loop import FeedbackType, GenerationLevel, LearningLoop, QueryLog, UserFeedback


class TestLearningLoop:
    """Test suite for LearningLoop."""

    @pytest.fixture
    def loop(self, tmp_path: Path) -> LearningLoop:
        """Create LearningLoop instance."""
        return LearningLoop(storage_path=tmp_path / "learning")

    def test_loop_initialization(self, loop: LearningLoop) -> None:
        """Test that loop initializes correctly."""
        assert loop.storage_path.exists()
        assert len(loop._query_logs) == 0
        assert len(loop._feedback) == 0

    def test_log_query(self, loop: LearningLoop) -> None:
        """Test logging a query."""
        loop.log_query(
            query_id="q1",
            query="What is Python?",
            level_used=GenerationLevel.L1,
            response="Python is a programming language",
            latency_ms=50.0,
            confidence=0.9,
        )

        logs = loop.get_logs()
        assert len(logs) == 1
        assert logs[0].query_id == "q1"
        assert logs[0].query == "What is Python?"
        assert logs[0].level_used == GenerationLevel.L1
        assert logs[0].latency_ms == 50.0
        assert logs[0].confidence == 0.9

    def test_log_query_with_silence(self, loop: LearningLoop) -> None:
        """Test logging a silenced query."""
        loop.log_query(
            query_id="q2",
            query="Hmm...",
            level_used=GenerationLevel.L0,
            response=None,
            latency_ms=1.0,
            confidence=0.95,
            silence_decision=SilenceType.YES,
        )

        logs = loop.get_logs()
        assert len(logs) == 1
        assert logs[0].silence_decision == SilenceType.YES
        assert logs[0].response is None

    def test_record_feedback(self, loop: LearningLoop) -> None:
        """Test recording user feedback."""
        loop.log_query(
            query_id="q3",
            query="Hello",
            level_used=GenerationLevel.L0,
            response="Hi",
            latency_ms=1.0,
            confidence=0.99,
        )

        loop.record_feedback(query_id="q3", feedback_type=FeedbackType.POSITIVE)

        feedback = loop.get_feedback(query_id="q3")
        assert len(feedback) == 1
        assert feedback[0].feedback_type == FeedbackType.POSITIVE
        assert feedback[0].query_id == "q3"

    def test_record_edited_feedback(self, loop: LearningLoop) -> None:
        """Test recording edited response feedback."""
        loop.log_query(
            query_id="q4",
            query="What is AI?",
            level_used=GenerationLevel.L2,
            response="AI is...",
            latency_ms=200.0,
            confidence=0.7,
        )

        loop.record_feedback(
            query_id="q4", feedback_type=FeedbackType.EDITED, edited_response="AI is artificial intelligence"
        )

        feedback = loop.get_feedback(query_id="q4")
        assert len(feedback) == 1
        assert feedback[0].feedback_type == FeedbackType.EDITED
        assert feedback[0].edited_response == "AI is artificial intelligence"

    def test_get_metrics_all_levels(self, loop: LearningLoop) -> None:
        """Test getting metrics for all levels."""
        # Log queries at different levels
        loop.log_query("q1", "test1", GenerationLevel.L0, "resp1", 1.0, 0.95)
        loop.log_query("q2", "test2", GenerationLevel.L1, "resp2", 50.0, 0.85)
        loop.log_query("q3", "test3", GenerationLevel.L2, "resp3", 200.0, 0.75)

        metrics = loop.get_metrics()

        assert metrics["count"] == 3
        assert metrics["avg_latency_ms"] == pytest.approx((1.0 + 50.0 + 200.0) / 3)
        assert metrics["avg_confidence"] == pytest.approx((0.95 + 0.85 + 0.75) / 3)

    def test_get_metrics_by_level(self, loop: LearningLoop) -> None:
        """Test getting metrics filtered by level."""
        loop.log_query("q1", "test1", GenerationLevel.L0, "resp1", 1.0, 0.95)
        loop.log_query("q2", "test2", GenerationLevel.L1, "resp2", 50.0, 0.85)
        loop.log_query("q3", "test3", GenerationLevel.L1, "resp3", 60.0, 0.80)

        l1_metrics = loop.get_metrics(GenerationLevel.L1)

        assert l1_metrics["count"] == 2
        assert l1_metrics["avg_latency_ms"] == pytest.approx((50.0 + 60.0) / 2)
        assert l1_metrics["avg_confidence"] == pytest.approx((0.85 + 0.80) / 2)

    def test_accuracy_calculation(self, loop: LearningLoop) -> None:
        """Test accuracy calculation from feedback."""
        # Log queries
        for i in range(5):
            loop.log_query(f"q{i}", f"test{i}", GenerationLevel.L2, f"resp{i}", 100.0, 0.8)

        # Positive feedback on 4/5
        for i in range(4):
            loop.record_feedback(f"q{i}", FeedbackType.POSITIVE)

        # Negative feedback on 1
        loop.record_feedback("q4", FeedbackType.NEGATIVE)

        metrics = loop.get_metrics()

        assert metrics["positive_count"] == 4
        assert metrics["negative_count"] == 1
        assert metrics["total_with_feedback"] == 5
        assert metrics["accuracy"] == pytest.approx(0.8)

    def test_distillation_candidates_insufficient_data(self, loop: LearningLoop) -> None:
        """Test that no candidates returned with insufficient data."""
        # Only log 10 queries (below min_count=100)
        for i in range(10):
            loop.log_query(f"q{i}", f"test{i}", GenerationLevel.L2, f"resp{i}", 100.0, 0.9)
            loop.record_feedback(f"q{i}", FeedbackType.POSITIVE)

        candidates = loop.get_distillation_candidates(min_count=100)

        assert len(candidates) == 0

    def test_distillation_candidates_low_accuracy(self, loop: LearningLoop) -> None:
        """Test that no candidates returned with low accuracy."""
        # Log 100 queries but low accuracy
        for i in range(100):
            loop.log_query(f"q{i}", f"test{i}", GenerationLevel.L2, f"resp{i}", 100.0, 0.9)

        # Only 50% positive feedback
        for i in range(50):
            loop.record_feedback(f"q{i}", FeedbackType.POSITIVE)
        for i in range(50, 100):
            loop.record_feedback(f"q{i}", FeedbackType.NEGATIVE)

        candidates = loop.get_distillation_candidates(min_accuracy=0.9)

        assert len(candidates) == 0

    def test_distillation_candidates_success(self, loop: LearningLoop) -> None:
        """Test successful candidate identification."""
        # Log 100 L2 queries with high accuracy
        for i in range(100):
            loop.log_query(f"q{i}", f"test{i}", GenerationLevel.L2, f"resp{i}", 100.0, 0.9)

        # 95% positive feedback
        for i in range(95):
            loop.record_feedback(f"q{i}", FeedbackType.POSITIVE)
        for i in range(95, 100):
            loop.record_feedback(f"q{i}", FeedbackType.NEGATIVE)

        candidates = loop.get_distillation_candidates(min_count=100, min_accuracy=0.9)

        assert len(candidates) > 0
        assert candidates[0]["pattern"] == "L2_high_accuracy"
        assert candidates[0]["count"] == 100
        assert candidates[0]["accuracy"] == pytest.approx(0.95)
        assert candidates[0]["suggested_target"] == GenerationLevel.L1

    def test_get_logs_with_limit(self, loop: LearningLoop) -> None:
        """Test getting logs with limit."""
        for i in range(20):
            loop.log_query(f"q{i}", f"test{i}", GenerationLevel.L0, f"resp{i}", 1.0, 0.9)

        logs = loop.get_logs(limit=5)

        assert len(logs) == 5
        # Should return last 5
        assert logs[0].query_id == "q15"
        assert logs[-1].query_id == "q19"

    def test_clear_buffers(self, loop: LearningLoop) -> None:
        """Test clearing in-memory buffers."""
        loop.log_query("q1", "test", GenerationLevel.L0, "resp", 1.0, 0.9)
        loop.record_feedback("q1", FeedbackType.POSITIVE)

        assert len(loop._query_logs) > 0
        assert len(loop._feedback) > 0

        loop.clear()

        assert len(loop._query_logs) == 0
        assert len(loop._feedback) == 0

    def test_metadata_preservation(self, loop: LearningLoop) -> None:
        """Test that metadata is preserved in logs."""
        metadata = {"user_id": "test_user", "session_id": "abc123"}

        loop.log_query(
            query_id="q1",
            query="test",
            level_used=GenerationLevel.L0,
            response="resp",
            latency_ms=1.0,
            confidence=0.9,
            metadata=metadata,
        )

        logs = loop.get_logs()
        assert logs[0].metadata == metadata

    def test_feedback_metadata(self, loop: LearningLoop) -> None:
        """Test that feedback metadata is preserved."""
        loop.log_query("q1", "test", GenerationLevel.L0, "resp", 1.0, 0.9)

        metadata = {"reason": "incorrect_fact"}
        loop.record_feedback("q1", FeedbackType.NEGATIVE, metadata=metadata)

        feedback = loop.get_feedback("q1")
        assert feedback[0].metadata == metadata
