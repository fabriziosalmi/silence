"""Tests for ContextAggregator component."""

import time
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from silence.proactive.context_aggregator import AggregatedContext, ContextAggregator
from silence.proactive.intent_predictor import IntentPrediction, IntentType
from silence.proactive.observers.file_watcher import FileEvent, FileEventType


class TestContextAggregator:
    """Test suite for ContextAggregator."""

    @pytest.fixture
    def aggregator(self, tmp_path: Path) -> ContextAggregator:
        """Create ContextAggregator instance."""
        return ContextAggregator(workspace_root=tmp_path)

    @pytest.fixture
    def sample_intent(self) -> IntentPrediction:
        """Create sample intent prediction."""
        return IntentPrediction(
            intent_type=IntentType.TEST_DRIVEN_WORKFLOW,
            confidence=0.9,
            reasoning="Test pattern detected",
            suggested_actions=["Run tests"],
            metadata={},
        )

    @pytest.fixture
    def sample_events(self) -> list[FileEvent]:
        """Create sample file events."""
        current_time = time.time()
        return [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("test_feature.py"),
                timestamp=current_time - 2,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("feature.py"),
                timestamp=current_time - 1,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("test_feature.py"),
                timestamp=current_time,
            ),
        ]

    def test_aggregator_initialization(self, aggregator: ContextAggregator, tmp_path: Path) -> None:
        """Test that aggregator initializes correctly."""
        assert aggregator.workspace_root == tmp_path

    def test_aggregate_basic(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test basic context aggregation."""
        context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

        assert isinstance(context, AggregatedContext)
        assert context.recent_file_events == sample_events
        assert context.predicted_intent == sample_intent
        assert context.confidence > 0.0

    def test_time_context_morning(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test morning time context."""
        with patch("silence.proactive.context_aggregator.datetime") as mock_datetime:
            mock_now = Mock()
            mock_now.hour = 10
            mock_now.weekday.return_value = 2  # Wednesday
            mock_now.strftime.return_value = "Wednesday"
            mock_datetime.now.return_value = mock_now

            context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

            assert context.time_of_day == "morning"
            assert context.work_hours is True
            assert context.day_of_week == "wednesday"

    def test_time_context_afternoon(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test afternoon time context."""
        with patch("silence.proactive.context_aggregator.datetime") as mock_datetime:
            mock_now = Mock()
            mock_now.hour = 14
            mock_now.weekday.return_value = 1  # Tuesday
            mock_now.strftime.return_value = "Tuesday"
            mock_datetime.now.return_value = mock_now

            context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

            assert context.time_of_day == "afternoon"
            assert context.work_hours is True

    def test_time_context_evening(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test evening time context."""
        with patch("silence.proactive.context_aggregator.datetime") as mock_datetime:
            mock_now = Mock()
            mock_now.hour = 19
            mock_now.weekday.return_value = 4  # Friday
            mock_now.strftime.return_value = "Friday"
            mock_datetime.now.return_value = mock_now

            context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

            assert context.time_of_day == "evening"
            assert context.work_hours is False

    def test_time_context_night(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test night time context."""
        with patch("silence.proactive.context_aggregator.datetime") as mock_datetime:
            mock_now = Mock()
            mock_now.hour = 23
            mock_now.weekday.return_value = 5  # Saturday
            mock_now.strftime.return_value = "Saturday"
            mock_datetime.now.return_value = mock_now

            context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

            assert context.time_of_day == "night"
            assert context.work_hours is False

    def test_weekend_not_work_hours(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test that weekend is not work hours."""
        with patch("silence.proactive.context_aggregator.datetime") as mock_datetime:
            mock_now = Mock()
            mock_now.hour = 10  # Would be work hours on weekday
            mock_now.weekday.return_value = 6  # Sunday
            mock_now.strftime.return_value = "Sunday"
            mock_datetime.now.return_value = mock_now

            context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

            assert context.work_hours is False

    def test_activity_level_low(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test low activity level."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path("file.py"), time.time()),
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.activity_level == "low"

    def test_activity_level_medium(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test medium activity level."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path(f"file{i}.py"), time.time()) for i in range(5)
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.activity_level == "medium"

    def test_activity_level_high(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test high activity level."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path(f"file{i}.py"), time.time()) for i in range(15)
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.activity_level == "high"

    def test_focus_area_code(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test code focus area detection."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path("module1.py"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("module2.py"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("module3.js"), time.time()),
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.focus_area == "code"

    def test_focus_area_tests(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test tests focus area detection."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path("test_module1.py"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("test_module2.py"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("module.py"), time.time()),
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.focus_area == "tests"

    def test_focus_area_docs(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test docs focus area detection."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path("README.md"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("guide.md"), time.time()),
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.focus_area == "docs"

    def test_focus_area_config(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test config focus area detection."""
        events = [
            FileEvent(FileEventType.MODIFIED, Path("config.json"), time.time()),
            FileEvent(FileEventType.MODIFIED, Path("settings.yaml"), time.time()),
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        assert context.focus_area == "config"

    def test_confidence_calculation_high_intent(
        self, aggregator: ContextAggregator, sample_events: list[FileEvent]
    ) -> None:
        """Test confidence calculation with high intent confidence."""
        high_intent = IntentPrediction(
            intent_type=IntentType.TEST_DRIVEN_WORKFLOW,
            confidence=0.95,
            reasoning="Strong TDD pattern",
            suggested_actions=[],
            metadata={},
        )

        context = aggregator.aggregate(sample_events, high_intent, git_enabled=False)

        assert context.confidence >= 0.95

    def test_confidence_boost_high_activity(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test confidence boost from high activity."""
        # Many events (high activity)
        events = [
            FileEvent(FileEventType.MODIFIED, Path(f"file{i}.py"), time.time()) for i in range(15)
        ]

        context = aggregator.aggregate(events, sample_intent, git_enabled=False)

        # Should have boost from high activity + event count
        assert context.confidence > sample_intent.confidence

    def test_git_context_disabled(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test that git context is empty when disabled."""
        context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

        assert context.current_branch is None
        assert context.uncommitted_changes == 0
        assert context.recent_commits == []

    def test_metadata_preservation(
        self,
        aggregator: ContextAggregator,
        sample_events: list[FileEvent],
        sample_intent: IntentPrediction,
    ) -> None:
        """Test that metadata is preserved."""
        context = aggregator.aggregate(sample_events, sample_intent, git_enabled=False)

        assert "event_count" in context.metadata
        assert context.metadata["event_count"] == len(sample_events)
        assert "intent_confidence" in context.metadata
        assert context.metadata["intent_confidence"] == sample_intent.confidence

    def test_empty_events(
        self, aggregator: ContextAggregator, sample_intent: IntentPrediction
    ) -> None:
        """Test aggregation with no events."""
        context = aggregator.aggregate([], sample_intent, git_enabled=False)

        assert context.activity_level == "low"
        assert context.focus_area is None
        assert len(context.recent_file_events) == 0
