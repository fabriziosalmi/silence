"""
Learning Loop - collects production traffic and feedback for continuous improvement.
"""

import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from silence.core.silence_engine import SilenceType


class GenerationLevel(Enum):
    """Generation levels (copied to avoid import issues)."""

    L0 = "l0"
    L1 = "l1"
    L2 = "l2"


class FeedbackType(Enum):
    """User feedback on generated responses."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    EDITED = "edited"
    IGNORED = "ignored"
    SILENCE_CORRECT = "silence_correct"
    SILENCE_INCORRECT = "silence_incorrect"


@dataclass
class UserFeedback:
    """User feedback on a query response."""

    query_id: str
    feedback_type: FeedbackType
    timestamp: float
    edited_response: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class QueryLog:
    """Log entry for a processed query."""

    query_id: str
    query: str
    level_used: GenerationLevel
    silence_decision: SilenceType | None
    response: str | None
    latency_ms: float
    timestamp: float
    confidence: float
    metadata: dict[str, Any] | None = None


class LearningLoop:
    """
    Collects production traffic and feedback to identify improvement opportunities.

    Responsibilities:
    - Log all queries with level, latency, confidence
    - Collect user feedback (positive/negative/edited)
    - Identify patterns for distillation (L2->L1, L1->L0)
    - Track accuracy metrics by level
    - Trigger pattern extraction and distillation
    """

    def __init__(self, storage_path: Path | None = None):
        """Initialize LearningLoop.

        Args:
            storage_path: Path to store logs and metrics
        """
        self.storage_path = storage_path or Path(".silence/learning")
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # In-memory buffers (for performance)
        self._query_logs: list[QueryLog] = []
        self._feedback: list[UserFeedback] = []
        self._max_buffer_size = 1000

    def log_query(
        self,
        query_id: str,
        query: str,
        level_used: GenerationLevel,
        response: str | None,
        latency_ms: float,
        confidence: float,
        silence_decision: SilenceType | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Log a processed query.

        Args:
            query_id: Unique query identifier
            query: Input query text
            level_used: Generation level that handled query
            response: Generated response (or None if silenced)
            latency_ms: Response latency in milliseconds
            confidence: Confidence score (0-1)
            silence_decision: Silence type if silenced
            metadata: Additional context
        """
        log = QueryLog(
            query_id=query_id,
            query=query,
            level_used=level_used,
            silence_decision=silence_decision,
            response=response,
            latency_ms=latency_ms,
            timestamp=time.time(),
            confidence=confidence,
            metadata=metadata,
        )

        self._query_logs.append(log)

        # Flush to disk if buffer full
        if len(self._query_logs) >= self._max_buffer_size:
            self._flush_logs()

    def record_feedback(
        self,
        query_id: str,
        feedback_type: FeedbackType,
        edited_response: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record user feedback on a query.

        Args:
            query_id: Query identifier
            feedback_type: Type of feedback
            edited_response: User's edited version (if edited)
            metadata: Additional context
        """
        feedback = UserFeedback(
            query_id=query_id,
            feedback_type=feedback_type,
            timestamp=time.time(),
            edited_response=edited_response,
            metadata=metadata,
        )

        self._feedback.append(feedback)

    def get_metrics(self, level: GenerationLevel | None = None) -> dict[str, Any]:
        """Get performance metrics.

        Args:
            level: Filter by generation level (None for all)

        Returns:
            Dictionary with metrics (accuracy, latency, counts)
        """
        logs = self._query_logs
        if level:
            logs = [log for log in logs if log.level_used == level]

        if not logs:
            return {"count": 0}

        # Calculate basic metrics
        total_count = len(logs)
        avg_latency = sum(log.latency_ms for log in logs) / total_count
        avg_confidence = sum(log.confidence for log in logs) / total_count

        # Match logs with feedback
        feedback_by_id = {fb.query_id: fb for fb in self._feedback}
        positive_count = 0
        negative_count = 0
        edited_count = 0
        total_with_feedback = 0

        for log in logs:
            if log.query_id in feedback_by_id:
                total_with_feedback += 1
                fb = feedback_by_id[log.query_id]
                if fb.feedback_type == FeedbackType.POSITIVE:
                    positive_count += 1
                elif fb.feedback_type == FeedbackType.NEGATIVE:
                    negative_count += 1
                elif fb.feedback_type == FeedbackType.EDITED:
                    edited_count += 1

        accuracy = positive_count / total_with_feedback if total_with_feedback > 0 else 0.0

        return {
            "count": total_count,
            "avg_latency_ms": avg_latency,
            "avg_confidence": avg_confidence,
            "accuracy": accuracy,
            "positive_count": positive_count,
            "negative_count": negative_count,
            "edited_count": edited_count,
            "total_with_feedback": total_with_feedback,
        }

    def get_distillation_candidates(
        self, min_count: int = 100, min_accuracy: float = 0.9
    ) -> list[dict[str, Any]]:
        """Identify query patterns suitable for distillation.

        Args:
            min_count: Minimum occurrences to consider
            min_accuracy: Minimum accuracy required

        Returns:
            List of distillation candidates with pattern info
        """
        candidates: list[dict[str, Any]] = []

        # Group L2 queries with positive feedback
        l2_logs = [log for log in self._query_logs if log.level_used == GenerationLevel.L2]

        if len(l2_logs) < min_count:
            return candidates

        # Simple candidate: all L2 with high accuracy
        l2_metrics = self.get_metrics(GenerationLevel.L2)

        if l2_metrics.get("accuracy", 0.0) >= min_accuracy and l2_metrics["count"] >= min_count:
            candidates.append(
                {
                    "pattern": "L2_high_accuracy",
                    "description": "L2 queries with high user satisfaction",
                    "count": l2_metrics["count"],
                    "accuracy": l2_metrics["accuracy"],
                    "avg_latency_ms": l2_metrics["avg_latency_ms"],
                    "suggested_target": GenerationLevel.L1,
                }
            )

        return candidates

    def clear(self) -> None:
        """Clear in-memory buffers."""
        self._query_logs.clear()
        self._feedback.clear()

    def _flush_logs(self) -> None:
        """Flush logs to persistent storage."""
        # TODO: Implement persistence (JSON/SQLite/Redis)
        # For now, just clear buffer
        pass

    def get_logs(
        self, level: GenerationLevel | None = None, limit: int | None = None
    ) -> list[QueryLog]:
        """Get query logs.

        Args:
            level: Filter by generation level
            limit: Maximum logs to return

        Returns:
            List of query logs
        """
        logs = self._query_logs

        if level:
            logs = [log for log in logs if log.level_used == level]

        if limit:
            logs = logs[-limit:]

        return logs

    def get_feedback(self, query_id: str | None = None) -> list[UserFeedback]:
        """Get feedback records.

        Args:
            query_id: Filter by query ID

        Returns:
            List of feedback records
        """
        if query_id:
            return [fb for fb in self._feedback if fb.query_id == query_id]

        return self._feedback
