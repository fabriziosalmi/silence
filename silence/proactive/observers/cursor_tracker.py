"""Cursor position tracker for detecting user focus and intent.

Tracks cursor movements to understand:
- Which files/functions user is examining
- Hover patterns (reading vs editing)
- Navigation patterns (jumping around vs sequential)
- Focus duration (deep work vs exploration)
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class CursorPosition:
    """Cursor position in a file."""

    file_path: Path
    line: int
    column: int
    timestamp: datetime


@dataclass
class CursorEvent:
    """Cursor movement event."""

    position: CursorPosition
    duration_ms: float  # Time spent at this position
    event_type: str  # "hover", "edit", "jump", "scroll"


class CursorTracker:
    """Track cursor movements and infer user intent."""

    def __init__(self, focus_threshold_ms: float = 500.0):
        """Initialize cursor tracker.

        Args:
            focus_threshold_ms: Min duration to consider a position "focused"
        """
        self.focus_threshold_ms = focus_threshold_ms
        self._current_position: Optional[CursorPosition] = None
        self._last_update: Optional[datetime] = None
        self._position_history: list[CursorEvent] = []
        self._focus_areas: dict[str, float] = {}  # file -> total focus time (ms)

        logger.info(f"Initialized CursorTracker with focus_threshold={focus_threshold_ms}ms")

    def update_position(
        self,
        file_path: str | Path,
        line: int,
        column: int,
    ) -> None:
        """Update current cursor position.

        Args:
            file_path: File path
            line: Line number (1-indexed)
            column: Column number (0-indexed)
        """
        now = datetime.now()
        file_path = Path(file_path)

        # Calculate duration at previous position
        if self._current_position and self._last_update:
            duration_ms = (now - self._last_update).total_seconds() * 1000

            # Determine event type
            event_type = self._classify_movement(
                self._current_position,
                file_path,
                line,
                duration_ms,
            )

            # Record event
            event = CursorEvent(
                position=self._current_position,
                duration_ms=duration_ms,
                event_type=event_type,
            )
            self._position_history.append(event)

            # Update focus areas
            file_key = str(self._current_position.file_path)
            if duration_ms >= self.focus_threshold_ms:
                self._focus_areas[file_key] = (
                    self._focus_areas.get(file_key, 0.0) + duration_ms
                )

        # Update current position
        self._current_position = CursorPosition(
            file_path=file_path,
            line=line,
            column=column,
            timestamp=now,
        )
        self._last_update = now

    def _classify_movement(
        self,
        prev_pos: CursorPosition,
        new_file: Path,
        new_line: int,
        duration_ms: float,
    ) -> str:
        """Classify cursor movement type.

        Args:
            prev_pos: Previous position
            new_file: New file path
            new_line: New line number
            duration_ms: Duration at previous position

        Returns:
            Movement type (hover/edit/jump/scroll)
        """
        # Different file = jump
        if prev_pos.file_path != new_file:
            return "jump"

        line_diff = abs(new_line - prev_pos.line)

        # Small movement + long duration = hover (reading/thinking)
        if line_diff <= 2 and duration_ms >= self.focus_threshold_ms:
            return "hover"

        # Small movement + short duration = edit (typing)
        if line_diff <= 2:
            return "edit"

        # Large movement = scroll or jump
        if line_diff > 10:
            return "jump"

        return "scroll"

    def get_current_file(self) -> Optional[Path]:
        """Get currently focused file.

        Returns:
            Current file path or None
        """
        return self._current_position.file_path if self._current_position else None

    def get_focused_areas(self, top_n: int = 5) -> list[tuple[str, float]]:
        """Get files with most focus time.

        Args:
            top_n: Number of top files to return

        Returns:
            List of (file_path, total_focus_ms) tuples
        """
        sorted_areas = sorted(
            self._focus_areas.items(),
            key=lambda x: x[1],
            reverse=True,
        )
        return sorted_areas[:top_n]

    def get_recent_files(self, minutes: int = 5) -> set[str]:
        """Get files accessed in recent time period.

        Args:
            minutes: Time window in minutes

        Returns:
            Set of file paths
        """
        cutoff = datetime.now() - timedelta(minutes=minutes)
        recent_files = {
            str(event.position.file_path)
            for event in self._position_history
            if event.position.timestamp >= cutoff
        }
        return recent_files

    def get_movement_pattern(self) -> str:
        """Analyze recent movement pattern.

        Returns:
            Pattern type (focused/exploring/jumping/idle)
        """
        if not self._position_history:
            return "idle"

        # Look at last 10 movements
        recent = self._position_history[-10:]

        # Count event types
        hovers = sum(1 for e in recent if e.event_type == "hover")
        jumps = sum(1 for e in recent if e.event_type == "jump")
        edits = sum(1 for e in recent if e.event_type == "edit")

        # Classify pattern
        if hovers >= 6:
            return "focused"  # Reading/thinking
        if jumps >= 5:
            return "exploring"  # Navigating around
        if edits >= 5:
            return "editing"  # Active coding
        if len({str(e.position.file_path) for e in recent}) >= 5:
            return "jumping"  # Switching between many files

        return "idle"

    def get_focus_duration(self, file_path: str | Path) -> float:
        """Get total focus time for a file.

        Args:
            file_path: File path

        Returns:
            Total focus time in milliseconds
        """
        file_key = str(file_path)
        return self._focus_areas.get(file_key, 0.0)

    def is_currently_editing(self) -> bool:
        """Check if user is currently editing (vs reading).

        Returns:
            True if recent activity suggests editing
        """
        if not self._position_history:
            return False

        # Check last 5 events
        recent = self._position_history[-5:]
        edit_count = sum(1 for e in recent if e.event_type == "edit")

        return edit_count >= 3

    def get_line_focus(self, file_path: str | Path) -> dict[int, float]:
        """Get focus time distribution across lines in a file.

        Args:
            file_path: File path

        Returns:
            Dict mapping line number to focus time (ms)
        """
        file_key = str(file_path)
        line_focus: dict[int, float] = {}

        for event in self._position_history:
            if str(event.position.file_path) == file_key:
                if event.duration_ms >= self.focus_threshold_ms:
                    line = event.position.line
                    line_focus[line] = line_focus.get(line, 0.0) + event.duration_ms

        return line_focus

    def get_stats(self) -> dict[str, float]:
        """Get cursor tracking statistics.

        Returns:
            Dict with movement stats
        """
        if not self._position_history:
            return {
                "total_events": 0,
                "avg_duration_ms": 0.0,
                "total_focus_time_ms": 0.0,
                "unique_files": 0,
            }

        total_events = len(self._position_history)
        total_duration = sum(e.duration_ms for e in self._position_history)
        avg_duration = total_duration / total_events if total_events > 0 else 0.0

        return {
            "total_events": total_events,
            "avg_duration_ms": avg_duration,
            "total_focus_time_ms": sum(self._focus_areas.values()),
            "unique_files": len(self._focus_areas),
            "hover_count": sum(
                1 for e in self._position_history if e.event_type == "hover"
            ),
            "edit_count": sum(
                1 for e in self._position_history if e.event_type == "edit"
            ),
            "jump_count": sum(
                1 for e in self._position_history if e.event_type == "jump"
            ),
        }

    def clear_history(self, keep_recent_minutes: int = 60) -> None:
        """Clear old history to save memory.

        Args:
            keep_recent_minutes: Keep events from last N minutes
        """
        if not self._position_history:
            return

        cutoff = datetime.now() - timedelta(minutes=keep_recent_minutes)

        # Keep only recent events
        self._position_history = [
            e for e in self._position_history
            if e.position.timestamp >= cutoff
        ]

        logger.info(
            f"Cleared cursor history, kept {len(self._position_history)} recent events"
        )
