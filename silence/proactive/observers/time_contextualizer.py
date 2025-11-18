"""Time contextualizer for understanding work patterns and optimal response timing.

Provides temporal context:
- Work hours vs off-hours
- Day of week patterns
- Session duration and breaks
- Optimal response timing based on user rhythm
"""

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class TimeContext(Enum):
    """Time-based context categories."""

    WORK_HOURS = "work_hours"  # 9am-5pm weekdays
    EXTENDED_HOURS = "extended_hours"  # 7am-9pm weekdays
    LATE_NIGHT = "late_night"  # 9pm-2am
    EARLY_MORNING = "early_morning"  # 5am-9am
    WEEKEND = "weekend"
    DEEP_NIGHT = "deep_night"  # 2am-5am


class WorkPhase(Enum):
    """Work session phase."""

    STARTING = "starting"  # First 30 min
    FOCUSED = "focused"  # Peak productivity
    FATIGUED = "fatigued"  # Need break soon
    BREAK = "break"  # Inactive period


@dataclass
class SessionInfo:
    """Work session information."""

    start_time: datetime
    last_activity: datetime
    total_duration_minutes: float
    activity_count: int
    breaks_taken: int
    current_phase: WorkPhase


class TimeContextualizer:
    """Understand temporal patterns and provide time-aware context."""

    def __init__(
        self,
        work_start: time = time(9, 0),
        work_end: time = time(17, 0),
        session_timeout_minutes: int = 15,
        focus_duration_minutes: int = 90,
    ):
        """Initialize time contextualizer.

        Args:
            work_start: Start of work hours
            work_end: End of work hours
            session_timeout_minutes: Minutes of inactivity to end session
            focus_duration_minutes: Expected deep focus duration
        """
        self.work_start = work_start
        self.work_end = work_end
        self.session_timeout = timedelta(minutes=session_timeout_minutes)
        self.focus_duration = timedelta(minutes=focus_duration_minutes)

        self._current_session: Optional[SessionInfo] = None
        self._session_history: list[SessionInfo] = []
        self._activity_times: list[datetime] = []

        logger.info(
            f"Initialized TimeContextualizer "
            f"(work: {work_start}-{work_end}, "
            f"timeout: {session_timeout_minutes}min)"
        )

    def record_activity(self) -> None:
        """Record user activity timestamp."""
        now = datetime.now()
        self._activity_times.append(now)

        # Start new session if needed
        if not self._current_session:
            self._start_session(now)
            return

        # Check if session timed out
        time_since_last = now - self._current_session.last_activity
        if time_since_last > self.session_timeout:
            # End current session and start new one
            self._end_session()
            self._start_session(now)
        else:
            # Continue current session
            self._current_session.last_activity = now
            self._current_session.activity_count += 1

            # Update session duration and phase
            duration = now - self._current_session.start_time
            self._current_session.total_duration_minutes = duration.total_seconds() / 60
            self._current_session.current_phase = self._determine_phase(duration)

    def _start_session(self, start_time: datetime) -> None:
        """Start a new work session.

        Args:
            start_time: Session start time
        """
        self._current_session = SessionInfo(
            start_time=start_time,
            last_activity=start_time,
            total_duration_minutes=0.0,
            activity_count=1,
            breaks_taken=0,
            current_phase=WorkPhase.STARTING,
        )
        logger.info(f"Started new work session at {start_time}")

    def _end_session(self) -> None:
        """End current work session."""
        if self._current_session:
            self._session_history.append(self._current_session)
            logger.info(
                f"Ended work session "
                f"(duration: {self._current_session.total_duration_minutes:.1f}min, "
                f"activities: {self._current_session.activity_count})"
            )
            self._current_session = None

    def _determine_phase(self, session_duration: timedelta) -> WorkPhase:
        """Determine current work phase based on session duration.

        Args:
            session_duration: Time since session start

        Returns:
            Current work phase
        """
        minutes = session_duration.total_seconds() / 60

        if minutes < 30:
            return WorkPhase.STARTING
        elif minutes < self.focus_duration.total_seconds() / 60:
            return WorkPhase.FOCUSED
        else:
            return WorkPhase.FATIGUED

    def get_time_context(self, dt: Optional[datetime] = None) -> TimeContext:
        """Get time context for a datetime.

        Args:
            dt: Datetime to analyze (None = now)

        Returns:
            Time context category
        """
        if dt is None:
            dt = datetime.now()

        # Check if weekend
        if dt.weekday() >= 5:  # Saturday=5, Sunday=6
            return TimeContext.WEEKEND

        # Check time of day
        current_time = dt.time()

        if time(2, 0) <= current_time < time(5, 0):
            return TimeContext.DEEP_NIGHT
        elif time(5, 0) <= current_time < time(9, 0):
            return TimeContext.EARLY_MORNING
        elif self.work_start <= current_time < self.work_end:
            return TimeContext.WORK_HOURS
        elif time(7, 0) <= current_time < time(21, 0):
            return TimeContext.EXTENDED_HOURS
        else:
            return TimeContext.LATE_NIGHT

    def get_current_session(self) -> Optional[SessionInfo]:
        """Get current active session.

        Returns:
            Current session info or None
        """
        if self._current_session:
            # Update duration before returning
            now = datetime.now()
            duration = now - self._current_session.start_time
            self._current_session.total_duration_minutes = (
                duration.total_seconds() / 60
            )

        return self._current_session

    def is_in_flow_state(self) -> bool:
        """Check if user is in deep focus/flow state.

        Returns:
            True if in focused work phase
        """
        if not self._current_session:
            return False

        return self._current_session.current_phase == WorkPhase.FOCUSED

    def should_suggest_break(self) -> bool:
        """Check if user should take a break.

        Returns:
            True if user has been working too long
        """
        if not self._current_session:
            return False

        return self._current_session.current_phase == WorkPhase.FATIGUED

    def get_optimal_response_delay(self) -> float:
        """Get optimal delay before showing proactive suggestions.

        Returns:
            Delay in seconds
        """
        context = self.get_time_context()
        session = self.get_current_session()

        # Base delay
        delay = 2.0

        # Late night = slower pace
        if context in [TimeContext.LATE_NIGHT, TimeContext.DEEP_NIGHT]:
            delay *= 2

        # Just started = give time to think
        if session and session.current_phase == WorkPhase.STARTING:
            delay *= 1.5

        # Fatigued = need more time
        if session and session.current_phase == WorkPhase.FATIGUED:
            delay *= 1.3

        return delay

    def get_activity_frequency(self, hours: int = 1) -> float:
        """Get activity frequency over time period.

        Args:
            hours: Time period in hours

        Returns:
            Activities per hour
        """
        cutoff = datetime.now() - timedelta(hours=hours)
        recent = [a for a in self._activity_times if a >= cutoff]

        return len(recent) / hours if hours > 0 else 0.0

    def get_most_productive_hours(self) -> list[int]:
        """Get hours of day with most activity.

        Returns:
            List of hours (0-23) sorted by activity
        """
        hour_counts: dict[int, int] = {}

        for activity_time in self._activity_times:
            hour = activity_time.hour
            hour_counts[hour] = hour_counts.get(hour, 0) + 1

        # Sort by count descending
        sorted_hours = sorted(
            hour_counts.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        return [hour for hour, _ in sorted_hours[:5]]

    def get_avg_session_duration(self) -> float:
        """Get average work session duration.

        Returns:
            Average duration in minutes
        """
        if not self._session_history:
            return 0.0

        total = sum(s.total_duration_minutes for s in self._session_history)
        return total / len(self._session_history)

    def get_stats(self) -> dict[str, any]:
        """Get time context statistics.

        Returns:
            Dict with temporal stats
        """
        current_session = self.get_current_session()

        return {
            "current_context": self.get_time_context().value,
            "in_session": current_session is not None,
            "session_phase": (
                current_session.current_phase.value if current_session else None
            ),
            "session_duration_min": (
                current_session.total_duration_minutes if current_session else 0.0
            ),
            "total_sessions": len(self._session_history),
            "avg_session_duration_min": self.get_avg_session_duration(),
            "activity_frequency_1h": self.get_activity_frequency(hours=1),
            "in_flow_state": self.is_in_flow_state(),
            "should_break": self.should_suggest_break(),
            "optimal_delay_sec": self.get_optimal_response_delay(),
        }
