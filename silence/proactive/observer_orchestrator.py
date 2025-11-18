"""Observer orchestrator for coordinating multiple context sources.

Combines signals from all observers to build comprehensive context:
- File changes (FileWatcher)
- Git activity (GitMonitor)
- Cursor focus (CursorTracker)
- Execution results (ExecutionMonitor)
- Time patterns (TimeContextualizer)
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from .cursor_tracker import CursorTracker
from .execution_monitor import ExecutionMonitor, ExecutionType, ExecutionStatus
from .file_watcher import FileWatcher
from .git_monitor import GitMonitor
from .time_contextualizer import TimeContextualizer, WorkPhase

logger = logging.getLogger(__name__)


class ActivityLevel(Enum):
    """Overall activity level."""

    IDLE = "idle"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    INTENSE = "intense"


@dataclass
class AggregatedContext:
    """Aggregated context from all observers."""

    timestamp: datetime
    activity_level: ActivityLevel
    current_file: Optional[Path]
    current_branch: Optional[str]
    git_intent: Optional[str]  # feat/fix/docs/etc
    cursor_pattern: str  # focused/exploring/editing/idle
    work_phase: Optional[WorkPhase]
    build_status: str  # healthy/broken/unknown
    recent_failures: list[str]
    focus_areas: list[str]  # Top files user is focusing on
    suggested_action: Optional[str]  # Proactive suggestion
    confidence: float  # 0.0-1.0


class ObserverOrchestrator:
    """Orchestrate multiple observers for comprehensive context."""

    def __init__(
        self,
        watch_path: Path,
        enable_git: bool = True,
        enable_cursor: bool = True,
        enable_execution: bool = True,
        enable_time: bool = True,
    ):
        """Initialize observer orchestrator.

        Args:
            watch_path: Root path to watch
            enable_git: Enable git monitoring
            enable_cursor: Enable cursor tracking
            enable_execution: Enable execution monitoring
            enable_time: Enable time contextualization
        """
        self.watch_path = Path(watch_path)

        # Initialize file watcher (always enabled)
        self.file_watcher = FileWatcher(watch_path=watch_path)

        # Initialize optional observers
        self.git_monitor: Optional[GitMonitor] = None
        if enable_git:
            try:
                self.git_monitor = GitMonitor(repo_path=watch_path)
            except ValueError as e:
                logger.warning(f"Git monitor disabled: {e}")

        self.cursor_tracker: Optional[CursorTracker] = None
        if enable_cursor:
            self.cursor_tracker = CursorTracker()

        self.execution_monitor: Optional[ExecutionMonitor] = None
        if enable_execution:
            self.execution_monitor = ExecutionMonitor()

        self.time_contextualizer: Optional[TimeContextualizer] = None
        if enable_time:
            self.time_contextualizer = TimeContextualizer()

        logger.info(
            f"Initialized ObserverOrchestrator "
            f"(git={enable_git}, cursor={enable_cursor}, "
            f"exec={enable_execution}, time={enable_time})"
        )

    def start(self) -> None:
        """Start all observers."""
        self.file_watcher.start()
        logger.info("Started observer orchestrator")

    def stop(self) -> None:
        """Stop all observers."""
        self.file_watcher.stop()
        logger.info("Stopped observer orchestrator")

    def record_cursor_position(
        self,
        file_path: str | Path,
        line: int,
        column: int,
    ) -> None:
        """Record cursor position update.

        Args:
            file_path: File path
            line: Line number
            column: Column number
        """
        if self.cursor_tracker:
            self.cursor_tracker.update_position(file_path, line, column)

        if self.time_contextualizer:
            self.time_contextualizer.record_activity()

    def record_execution(
        self,
        execution_type: ExecutionType,
        command: str,
        exit_code: int,
        duration_ms: float,
        stdout: str = "",
        stderr: str = "",
    ) -> None:
        """Record program execution.

        Args:
            execution_type: Type of execution
            command: Command run
            exit_code: Exit code
            duration_ms: Duration in milliseconds
            stdout: Standard output
            stderr: Standard error
        """
        if self.execution_monitor:
            self.execution_monitor.record_execution(
                execution_type=execution_type,
                command=command,
                exit_code=exit_code,
                duration_ms=duration_ms,
                stdout=stdout,
                stderr=stderr,
            )

        if self.time_contextualizer:
            self.time_contextualizer.record_activity()

    def get_aggregated_context(self) -> AggregatedContext:
        """Build aggregated context from all observers.

        Returns:
            Aggregated context snapshot
        """
        # File watching context
        recent_file_events = self.file_watcher.get_recent_events(limit=5)
        file_activity = len(recent_file_events)

        # Git context
        current_branch = None
        git_intent = None
        if self.git_monitor:
            current_branch = self.git_monitor.get_current_branch()
            git_events = self.git_monitor.check_for_changes()
            if git_events and git_events[-1].commit_message:
                git_intent = self.git_monitor.get_commit_intent(
                    git_events[-1].commit_message
                )

        # Cursor context
        current_file = None
        cursor_pattern = "idle"
        focus_areas = []
        if self.cursor_tracker:
            current_file = self.cursor_tracker.get_current_file()
            cursor_pattern = self.cursor_tracker.get_movement_pattern()
            focus_areas = [
                path for path, _ in self.cursor_tracker.get_focused_areas(top_n=3)
            ]

        # Execution context
        build_status = "unknown"
        recent_failures = []
        if self.execution_monitor:
            build_status = "broken" if self.execution_monitor.is_build_broken() else "healthy"
            failures = self.execution_monitor.get_recent_failures(count=3)
            recent_failures = [
                f.command for f in failures
            ]

        # Time context
        work_phase = None
        if self.time_contextualizer:
            session = self.time_contextualizer.get_current_session()
            work_phase = session.current_phase if session else None

        # Determine activity level
        activity_level = self._calculate_activity_level(
            file_activity=file_activity,
            cursor_pattern=cursor_pattern,
            work_phase=work_phase,
        )

        # Generate suggested action
        suggested_action, confidence = self._suggest_action(
            activity_level=activity_level,
            build_status=build_status,
            cursor_pattern=cursor_pattern,
            work_phase=work_phase,
            git_intent=git_intent,
        )

        return AggregatedContext(
            timestamp=datetime.now(),
            activity_level=activity_level,
            current_file=current_file,
            current_branch=current_branch,
            git_intent=git_intent,
            cursor_pattern=cursor_pattern,
            work_phase=work_phase,
            build_status=build_status,
            recent_failures=recent_failures,
            focus_areas=focus_areas,
            suggested_action=suggested_action,
            confidence=confidence,
        )

    def _calculate_activity_level(
        self,
        file_activity: int,
        cursor_pattern: str,
        work_phase: Optional[WorkPhase],
    ) -> ActivityLevel:
        """Calculate overall activity level.

        Args:
            file_activity: Number of recent file events
            cursor_pattern: Cursor movement pattern
            work_phase: Current work phase

        Returns:
            Activity level
        """
        # Base score
        score = 0

        # File activity (0-3 points)
        if file_activity >= 5:
            score += 3
        elif file_activity >= 3:
            score += 2
        elif file_activity >= 1:
            score += 1

        # Cursor activity (0-3 points)
        if cursor_pattern == "editing":
            score += 3
        elif cursor_pattern == "focused":
            score += 2
        elif cursor_pattern in ["exploring", "jumping"]:
            score += 1

        # Work phase (0-2 points)
        if work_phase == WorkPhase.FOCUSED:
            score += 2
        elif work_phase in [WorkPhase.STARTING, WorkPhase.FATIGUED]:
            score += 1

        # Map score to level
        if score >= 7:
            return ActivityLevel.INTENSE
        elif score >= 5:
            return ActivityLevel.HIGH
        elif score >= 3:
            return ActivityLevel.MODERATE
        elif score >= 1:
            return ActivityLevel.LOW
        else:
            return ActivityLevel.IDLE

    def _suggest_action(
        self,
        activity_level: ActivityLevel,
        build_status: str,
        cursor_pattern: str,
        work_phase: Optional[WorkPhase],
        git_intent: Optional[str],
    ) -> tuple[Optional[str], float]:
        """Suggest proactive action based on context.

        Args:
            activity_level: Current activity level
            build_status: Build status
            cursor_pattern: Cursor pattern
            work_phase: Work phase
            git_intent: Git commit intent

        Returns:
            Tuple of (suggestion, confidence)
        """
        # Build broken - suggest fix
        if build_status == "broken":
            return "Fix failing tests/build", 0.9

        # Fatigued - suggest break
        if work_phase == WorkPhase.FATIGUED:
            return "Consider taking a break", 0.7

        # High editing activity + test intent - suggest running tests
        if cursor_pattern == "editing" and git_intent == "test":
            return "Run tests to validate changes", 0.8

        # Feature work + focused - generate related tests
        if git_intent == "feat" and cursor_pattern == "focused":
            return "Generate tests for new feature", 0.75

        # Exploring pattern - suggest documentation
        if cursor_pattern == "exploring":
            return "Search documentation for current topic", 0.6

        # Moderate activity - warm up cache
        if activity_level in [ActivityLevel.MODERATE, ActivityLevel.HIGH]:
            return "Warm up cache for likely queries", 0.5

        return None, 0.0

    def get_stats(self) -> dict[str, any]:
        """Get statistics from all observers.

        Returns:
            Combined stats dict
        """
        stats = {
            "file_watcher": self.file_watcher.get_stats(),
        }

        if self.git_monitor:
            stats["git_monitor"] = self.git_monitor.get_stats()

        if self.cursor_tracker:
            stats["cursor_tracker"] = self.cursor_tracker.get_stats()

        if self.execution_monitor:
            stats["execution_monitor"] = self.execution_monitor.get_stats()

        if self.time_contextualizer:
            stats["time_contextualizer"] = self.time_contextualizer.get_stats()

        return stats
