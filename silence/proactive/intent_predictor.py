"""
Intent Predictor - predicts user intent based on workspace context.
"""

from dataclasses import dataclass
from enum import Enum

from silence.proactive.observers.file_watcher import FileEvent, FileEventType


class IntentType(Enum):
    """Types of user intents that can be predicted."""

    TEST_DRIVEN_WORKFLOW = "test_driven_workflow"
    REFACTORING = "refactoring"
    DEBUG_CYCLE = "debug_cycle"
    DOCUMENTATION_UPDATE = "documentation_update"
    NEW_FEATURE = "new_feature"
    UNKNOWN = "unknown"


@dataclass
class IntentPrediction:
    """Prediction of user intent."""

    intent_type: IntentType
    confidence: float
    reasoning: str
    suggested_actions: list[str]
    metadata: dict


class IntentPredictor:
    """
    Predicts user intent based on file activity patterns.

    Uses simple heuristics to classify common development workflows.
    """

    def __init__(self, confidence_threshold: float = 0.6):
        """Initialize IntentPredictor.

        Args:
            confidence_threshold: Minimum confidence to return prediction
        """
        self.confidence_threshold = confidence_threshold
        self._events: list[FileEvent] = []

    def predict(self, events: list[FileEvent]) -> IntentPrediction:
        """
        Predict intent from sequence of file events.

        Args:
            events: List of recent FileEvents

        Returns:
            IntentPrediction with type, confidence, and suggestions
        """
        if not events:
            return IntentPrediction(
                intent_type=IntentType.UNKNOWN,
                confidence=0.0,
                reasoning="No events to analyze",
                suggested_actions=[],
                metadata={},
            )

        # Store events for detectors
        self._events = events

        # Extract features from events
        features = self._extract_features(events)

        # Apply heuristics in priority order (more specific first)
        predictions = [
            self._detect_debug_cycle(features),
            self._detect_new_feature(features),
            self._detect_test_driven_workflow(features),
            self._detect_documentation_update(features),
            self._detect_refactoring(features),
        ]

        # Get highest confidence prediction
        best_prediction = max(predictions, key=lambda p: p.confidence)

        # Return unknown if below threshold
        if best_prediction.confidence < self.confidence_threshold:
            return IntentPrediction(
                intent_type=IntentType.UNKNOWN,
                confidence=best_prediction.confidence,
                reasoning=f"Confidence {best_prediction.confidence:.2f} below threshold",
                suggested_actions=["Continue observing"],
                metadata=features,
            )

        return best_prediction

    def _extract_features(self, events: list[FileEvent]) -> dict:
        """Extract features from event sequence."""
        features = {
            "total_events": len(events),
            "created_count": 0,
            "modified_count": 0,
            "deleted_count": 0,
            "test_files": 0,
            "code_files": 0,
            "doc_files": 0,
            "has_test_pattern": False,
            "has_impl_pattern": False,
            "rapid_edits": False,
            "file_types": set(),
        }

        # Count event types
        for event in events:
            if event.event_type == FileEventType.CREATED:
                features["created_count"] += 1
            elif event.event_type == FileEventType.MODIFIED:
                features["modified_count"] += 1
            elif event.event_type == FileEventType.DELETED:
                features["deleted_count"] += 1

            # Categorize files
            file_name = event.file_path.name.lower()
            file_ext = event.file_path.suffix

            if "test" in file_name:
                features["test_files"] += 1
                features["has_test_pattern"] = True
            elif file_ext in {".py", ".js", ".ts", ".java", ".cpp"}:
                features["code_files"] += 1
                features["has_impl_pattern"] = True
            elif file_ext in {".md", ".rst", ".txt"}:
                features["doc_files"] += 1

            features["file_types"].add(file_ext)

        # Detect rapid edits (multiple modifications)
        if features["modified_count"] > 3:
            features["rapid_edits"] = True

        return features

    def _detect_test_driven_workflow(self, features: dict) -> IntentPrediction:
        """Detect test-driven development pattern."""
        confidence = 0.0

        # Test file created/modified recently
        if features["has_test_pattern"]:
            confidence += 0.4

        # Implementation file also touched
        if features["has_impl_pattern"]:
            confidence += 0.3

        # Pattern: test created before impl modified
        if features["test_files"] > 0 and features["code_files"] > 0:
            confidence += 0.3

        return IntentPrediction(
            intent_type=IntentType.TEST_DRIVEN_WORKFLOW,
            confidence=min(confidence, 1.0),
            reasoning="Test and implementation files modified in sequence",
            suggested_actions=[
                "Pre-generate implementation code for test",
                "Suggest test assertions",
                "Offer to run tests after implementation",
            ],
            metadata={"pattern": "tdd", **features},
        )

    def _detect_refactoring(self, features: dict) -> IntentPrediction:
        """Detect refactoring activity."""
        confidence = 0.0

        # Multiple rapid edits suggest refactoring
        if features["rapid_edits"]:
            confidence += 0.5

        # Deletions suggest cleanup
        if features["deleted_count"] > 0:
            confidence += 0.2

        # Multiple code files touched
        if features["code_files"] > 2:
            confidence += 0.3

        return IntentPrediction(
            intent_type=IntentType.REFACTORING,
            confidence=min(confidence, 1.0),
            reasoning="Multiple rapid edits across code files suggest refactoring",
            suggested_actions=[
                "Suggest extract method/function",
                "Identify duplicated code",
                "Offer automated refactoring tools",
            ],
            metadata={"pattern": "refactoring", **features},
        )

    def _detect_debug_cycle(self, features: dict) -> IntentPrediction:
        """Detect debugging activity."""
        confidence = 0.0

        # Count unique files for single-file detection
        file_paths = {str(e.file_path) for e in self._events}

        # Very rapid edits suggest trial-and-error
        if features["modified_count"] > 5:
            confidence += 0.6

        # Single file focus is critical for debug detection
        if len(file_paths) == 1 and features["rapid_edits"]:
            confidence += 0.4

        return IntentPrediction(
            intent_type=IntentType.DEBUG_CYCLE,
            confidence=min(confidence, 1.0),
            reasoning="Rapid modifications to single file suggest debugging",
            suggested_actions=[
                "Suggest adding logging statements",
                "Offer to analyze recent errors",
                "Recommend debugging breakpoints",
            ],
            metadata={"pattern": "debug", **features},
        )

    def _detect_documentation_update(self, features: dict) -> IntentPrediction:
        """Detect documentation update."""
        confidence = 0.0

        # Doc files being edited
        if features["doc_files"] > 0:
            confidence += 0.7

        # No code files (pure doc update)
        if features["doc_files"] > 0 and features["code_files"] == 0:
            confidence += 0.3

        return IntentPrediction(
            intent_type=IntentType.DOCUMENTATION_UPDATE,
            confidence=min(confidence, 1.0),
            reasoning="Documentation files being updated",
            suggested_actions=[
                "Generate documentation from code",
                "Check for outdated examples",
                "Suggest related docs to update",
            ],
            metadata={"pattern": "documentation", **features},
        )

    def _detect_new_feature(self, features: dict) -> IntentPrediction:
        """Detect new feature development."""
        confidence = 0.0

        # Check if both test and impl files were CREATED (not just modified)
        created_test = any(
            e.event_type == FileEventType.CREATED and "test" in str(e.file_path).lower()
            for e in self._events
        )
        created_impl = any(
            e.event_type == FileEventType.CREATED and "test" not in str(e.file_path).lower()
            for e in self._events
        )

        # New files created
        if features["created_count"] > 0:
            confidence += 0.3

        # Both test and impl files CREATED (stronger signal than TDD)
        if created_test and created_impl:
            confidence += 0.5

        # No TDD pattern (differentiate from test_driven_workflow)
        if not features["has_test_pattern"] or features["created_count"] > 1:
            confidence += 0.2

        return IntentPrediction(
            intent_type=IntentType.NEW_FEATURE,
            confidence=min(confidence, 1.0),
            reasoning="New files created with tests suggest new feature",
            suggested_actions=[
                "Suggest boilerplate code",
                "Generate scaffolding",
                "Recommend similar features to reference",
            ],
            metadata={"pattern": "new_feature", **features},
        )
