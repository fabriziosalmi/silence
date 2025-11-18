"""Tests for IntentPredictor component."""

from pathlib import Path

import pytest

from silence.proactive.intent_predictor import IntentPredictor, IntentType
from silence.proactive.observers.file_watcher import FileEvent, FileEventType


class TestIntentPredictor:
    """Test suite for IntentPredictor."""

    @pytest.fixture
    def predictor(self) -> IntentPredictor:
        """Create IntentPredictor instance."""
        return IntentPredictor(confidence_threshold=0.6)

    def test_predictor_initialization(self, predictor: IntentPredictor) -> None:
        """Test that predictor initializes correctly."""
        assert predictor.confidence_threshold == 0.6

    def test_empty_events_returns_unknown(self, predictor: IntentPredictor) -> None:
        """Test that empty events list returns UNKNOWN intent."""
        prediction = predictor.predict([])

        assert prediction.intent_type == IntentType.UNKNOWN
        assert prediction.confidence == 0.0

    def test_test_driven_workflow_detection(self, predictor: IntentPredictor) -> None:
        """Test detection of TDD workflow."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path("test_user.py"),
                timestamp=current_time,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("test_user.py"),
                timestamp=current_time + 1,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("user.py"),
                timestamp=current_time + 2,
            ),
        ]

        prediction = predictor.predict(events)

        assert prediction.intent_type == IntentType.TEST_DRIVEN_WORKFLOW
        assert prediction.confidence >= 0.6
        assert "test" in prediction.reasoning.lower()

    def test_refactoring_detection(self, predictor: IntentPredictor) -> None:
        """Test detection of refactoring activity."""
        import time

        current_time = time.time()

        # Multiple rapid edits to multiple files
        events = [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("module1.py"),
                timestamp=current_time + i * 0.1,
            )
            for i in range(5)
        ]
        events.extend(
            [
                FileEvent(
                    event_type=FileEventType.MODIFIED,
                    file_path=Path("module2.py"),
                    timestamp=current_time + 5,
                ),
                FileEvent(
                    event_type=FileEventType.MODIFIED,
                    file_path=Path("module3.py"),
                    timestamp=current_time + 6,
                ),
            ]
        )

        prediction = predictor.predict(events)

        assert prediction.intent_type == IntentType.REFACTORING
        assert prediction.confidence >= 0.6

    def test_debug_cycle_detection(self, predictor: IntentPredictor) -> None:
        """Test detection of debugging cycle."""
        import time

        current_time = time.time()

        # Many rapid edits to single file
        events = [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("buggy_code.py"),
                timestamp=current_time + i * 0.1,
            )
            for i in range(8)
        ]

        prediction = predictor.predict(events)

        assert prediction.intent_type == IntentType.DEBUG_CYCLE
        assert prediction.confidence >= 0.6
        assert "debug" in prediction.reasoning.lower()

    def test_documentation_update_detection(self, predictor: IntentPredictor) -> None:
        """Test detection of documentation update."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("README.md"),
                timestamp=current_time,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("docs/guide.md"),
                timestamp=current_time + 1,
            ),
        ]

        prediction = predictor.predict(events)

        assert prediction.intent_type == IntentType.DOCUMENTATION_UPDATE
        assert prediction.confidence >= 0.6

    def test_new_feature_detection(self, predictor: IntentPredictor) -> None:
        """Test detection of new feature development."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path("new_feature.py"),
                timestamp=current_time,
            ),
            FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path("test_new_feature.py"),
                timestamp=current_time + 1,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("new_feature.py"),
                timestamp=current_time + 2,
            ),
        ]

        prediction = predictor.predict(events)

        assert prediction.intent_type == IntentType.NEW_FEATURE
        assert prediction.confidence >= 0.6

    def test_low_confidence_returns_unknown(self, predictor: IntentPredictor) -> None:
        """Test that low confidence returns UNKNOWN."""
        import time

        current_time = time.time()

        # Ambiguous activity
        events = [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("config.json"),
                timestamp=current_time,
            ),
        ]

        prediction = predictor.predict(events)

        # Should be below threshold
        assert prediction.confidence < 0.6

    def test_feature_extraction(self, predictor: IntentPredictor) -> None:
        """Test feature extraction from events."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path("test_feature.py"),
                timestamp=current_time,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("feature.py"),
                timestamp=current_time + 1,
            ),
            FileEvent(
                event_type=FileEventType.DELETED,
                file_path=Path("old_code.py"),
                timestamp=current_time + 2,
            ),
        ]

        features = predictor._extract_features(events)

        assert features["total_events"] == 3
        assert features["created_count"] == 1
        assert features["modified_count"] == 1
        assert features["deleted_count"] == 1
        assert features["test_files"] >= 1
        assert features["code_files"] >= 1
        assert features["has_test_pattern"] is True

    def test_suggested_actions_present(self, predictor: IntentPredictor) -> None:
        """Test that predictions include suggested actions."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path("test_module.py"),
                timestamp=current_time,
            ),
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("module.py"),
                timestamp=current_time + 1,
            ),
        ]

        prediction = predictor.predict(events)

        assert len(prediction.suggested_actions) > 0
        assert all(isinstance(action, str) for action in prediction.suggested_actions)

    def test_metadata_includes_features(self, predictor: IntentPredictor) -> None:
        """Test that prediction metadata includes extracted features."""
        import time

        current_time = time.time()

        events = [
            FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path("code.py"),
                timestamp=current_time,
            ),
        ]

        prediction = predictor.predict(events)

        assert "total_events" in prediction.metadata
        assert "file_types" in prediction.metadata
