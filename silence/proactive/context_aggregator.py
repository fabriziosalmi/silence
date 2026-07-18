"""
Context Aggregator - fuses multiple signal sources into unified context.
"""

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from silence.proactive.intent_predictor import IntentPrediction
from silence.proactive.observers.file_watcher import FileEvent


@dataclass
class AggregatedContext:
    """Unified context combining multiple signal sources."""

    # File activity signals
    recent_file_events: list[FileEvent]
    predicted_intent: IntentPrediction

    # Temporal signals
    time_of_day: str  # morning/afternoon/evening/night
    day_of_week: str  # monday/tuesday/...
    work_hours: bool  # typical working hours

    # Git signals (optional)
    current_branch: str | None
    uncommitted_changes: int
    recent_commits: list[str]

    # Aggregate features
    activity_level: str  # low/medium/high
    focus_area: str | None  # code/tests/docs/config
    confidence: float  # overall context confidence (0-1)

    # Metadata
    timestamp: float
    metadata: dict[str, Any]


class ContextAggregator:
    """
    Aggregates multiple signal sources into unified context for proactive inference.

    Combines:
    - FileWatcher events (file activity patterns)
    - IntentPredictor signals (predicted user workflow)
    - Time context (hour, day, work hours)
    - Git state (branch, changes, commits)
    - Activity metrics (event frequency, focus areas)
    """

    def __init__(self, workspace_root: Path | None = None):
        """Initialize ContextAggregator.

        Args:
            workspace_root: Workspace root for git operations
        """
        self.workspace_root = workspace_root or Path.cwd()

    def aggregate(
        self,
        file_events: list[FileEvent],
        predicted_intent: IntentPrediction,
        git_enabled: bool = True,
    ) -> AggregatedContext:
        """Aggregate context from multiple sources.

        Args:
            file_events: Recent file system events
            predicted_intent: Predicted user intent
            git_enabled: Whether to collect git signals

        Returns:
            Unified aggregated context
        """
        # Temporal context
        now = datetime.now()
        time_context = self._get_time_context(now)

        # Git context (if enabled)
        git_context = self._get_git_context() if git_enabled else self._empty_git_context()

        # Activity analysis
        activity_context = self._analyze_activity(file_events)

        # Compute overall confidence
        confidence = self._compute_confidence(predicted_intent, activity_context, len(file_events))

        return AggregatedContext(
            recent_file_events=file_events,
            predicted_intent=predicted_intent,
            time_of_day=time_context["time_of_day"],
            day_of_week=time_context["day_of_week"],
            work_hours=time_context["work_hours"],
            current_branch=git_context["branch"],
            uncommitted_changes=git_context["uncommitted_changes"],
            recent_commits=git_context["recent_commits"],
            activity_level=activity_context["activity_level"],
            focus_area=activity_context["focus_area"],
            confidence=confidence,
            timestamp=time.time(),
            metadata={
                "event_count": len(file_events),
                "intent_confidence": predicted_intent.confidence,
            },
        )

    def _get_time_context(self, now: datetime) -> dict[str, Any]:
        """Extract temporal context."""
        hour = now.hour

        # Time of day classification
        if 5 <= hour < 12:
            time_of_day = "morning"
        elif 12 <= hour < 17:
            time_of_day = "afternoon"
        elif 17 <= hour < 21:
            time_of_day = "evening"
        else:
            time_of_day = "night"

        # Work hours (9am-6pm weekdays)
        is_weekday = now.weekday() < 5
        work_hours = is_weekday and 9 <= hour < 18

        return {
            "time_of_day": time_of_day,
            "day_of_week": now.strftime("%A").lower(),
            "work_hours": work_hours,
        }

    def _get_git_context(self) -> dict[str, Any]:
        """Extract git repository context."""
        import subprocess

        try:
            # Get current branch
            result = subprocess.run(
                ["git", "branch", "--show-current"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                timeout=1,
            )
            current_branch = result.stdout.strip() if result.returncode == 0 else None

            # Get uncommitted changes count
            result = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                timeout=1,
            )
            uncommitted_changes = (
                len(result.stdout.strip().split("\n"))
                if result.returncode == 0 and result.stdout.strip()
                else 0
            )

            # Get recent commits (last 3)
            result = subprocess.run(
                ["git", "log", "-3", "--oneline"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                timeout=1,
            )
            recent_commits = (
                [line.strip() for line in result.stdout.strip().split("\n")]
                if result.returncode == 0 and result.stdout.strip()
                else []
            )

            return {
                "branch": current_branch,
                "uncommitted_changes": uncommitted_changes,
                "recent_commits": recent_commits,
            }

        except (subprocess.TimeoutExpired, FileNotFoundError):
            return self._empty_git_context()

    def _empty_git_context(self) -> dict[str, Any]:
        """Return empty git context."""
        return {
            "branch": None,
            "uncommitted_changes": 0,
            "recent_commits": [],
        }

    def _analyze_activity(self, file_events: list[FileEvent]) -> dict[str, Any]:
        """Analyze activity patterns from file events."""
        if not file_events:
            return {
                "activity_level": "low",
                "focus_area": None,
            }

        # Classify activity level by event count
        event_count = len(file_events)
        if event_count < 3:
            activity_level = "low"
        elif event_count < 10:
            activity_level = "medium"
        else:
            activity_level = "high"

        # Determine focus area from file types
        # Test files have priority
        test_count = sum(1 for e in file_events if "test" in str(e.file_path).lower())
        doc_count = sum(1 for e in file_events if e.file_path.suffix in {".md", ".rst", ".txt"})
        config_count = sum(
            1
            for e in file_events
            if e.file_path.suffix in {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}
        )
        # Code files (excluding tests)
        code_count = sum(
            1
            for e in file_events
            if e.file_path.suffix in {".py", ".js", ".ts", ".java", ".cpp"}
            and "test" not in str(e.file_path).lower()
        )

        # Determine primary focus
        max_count = max(code_count, test_count, doc_count, config_count)
        if max_count == 0:
            focus_area = None
        elif test_count == max_count:
            focus_area = "tests"
        elif doc_count == max_count:
            focus_area = "docs"
        elif config_count == max_count:
            focus_area = "config"
        else:
            focus_area = "code"

        return {
            "activity_level": activity_level,
            "focus_area": focus_area,
        }

    def _compute_confidence(
        self, predicted_intent: IntentPrediction, activity_context: dict[str, Any], event_count: int
    ) -> float:
        """Compute overall context confidence.

        Args:
            predicted_intent: Intent prediction with confidence
            activity_context: Activity analysis results
            event_count: Number of events

        Returns:
            Confidence score (0-1)
        """
        # Base confidence from intent prediction
        base_confidence = predicted_intent.confidence

        # Boost for high activity
        activity_boost = 0.0
        if activity_context["activity_level"] == "high":
            activity_boost = 0.1
        elif activity_context["activity_level"] == "medium":
            activity_boost = 0.05

        # Boost for sufficient events
        event_boost = 0.0
        if event_count >= 10:
            event_boost = 0.1
        elif event_count >= 5:
            event_boost = 0.05

        # Combine (capped at 1.0)
        total_confidence = min(base_confidence + activity_boost + event_boost, 1.0)

        return total_confidence
