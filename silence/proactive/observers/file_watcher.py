"""
File system watcher for proactive inference.

Monitors workspace file changes and emits events for intent prediction.
"""

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Deque

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer


class FileEventType(Enum):
    """Types of file system events."""

    CREATED = "created"
    MODIFIED = "modified"
    DELETED = "deleted"
    MOVED = "moved"


@dataclass
class FileEvent:
    """Represents a file system event."""

    event_type: FileEventType
    file_path: Path
    timestamp: float
    is_directory: bool = False
    metadata: dict | None = None

    def __post_init__(self) -> None:
        """Ensure file_path is a Path object."""
        if not isinstance(self.file_path, Path):
            self.file_path = Path(self.file_path)
        if self.metadata is None:
            self.metadata = {}


class FileWatcherEventHandler(FileSystemEventHandler):
    """Handles file system events from watchdog."""

    def __init__(
        self,
        callback: Callable[[FileEvent], None],
        file_extensions: set[str] | None = None,
    ) -> None:
        """
        Initialize event handler.

        Args:
            callback: Function to call with FileEvent
            file_extensions: Set of extensions to watch (e.g., {'.py', '.js'})
        """
        super().__init__()
        self.callback = callback
        self.file_extensions = file_extensions or {
            ".py",
            ".js",
            ".ts",
            ".jsx",
            ".tsx",
            ".md",
            ".json",
            ".yaml",
            ".yml",
            ".toml",
        }

    def _should_process(self, src_path: str) -> bool:
        """Check if file should be processed based on extension."""
        path = Path(src_path)
        # Ignore hidden files and directories
        if any(part.startswith(".") for part in path.parts):
            # But allow .github, .vscode, etc
            if not any(part in {".github", ".vscode"} for part in path.parts):
                return False
        # Check extension
        return path.suffix in self.file_extensions

    def on_created(self, event: FileSystemEvent) -> None:
        """Handle file/directory creation."""
        if not event.is_directory and self._should_process(event.src_path):
            file_event = FileEvent(
                event_type=FileEventType.CREATED,
                file_path=Path(event.src_path),
                timestamp=time.time(),
                is_directory=event.is_directory,
            )
            self.callback(file_event)

    def on_modified(self, event: FileSystemEvent) -> None:
        """Handle file/directory modification."""
        if not event.is_directory and self._should_process(event.src_path):
            file_event = FileEvent(
                event_type=FileEventType.MODIFIED,
                file_path=Path(event.src_path),
                timestamp=time.time(),
                is_directory=event.is_directory,
            )
            self.callback(file_event)

    def on_deleted(self, event: FileSystemEvent) -> None:
        """Handle file/directory deletion."""
        if not event.is_directory and self._should_process(event.src_path):
            file_event = FileEvent(
                event_type=FileEventType.DELETED,
                file_path=Path(event.src_path),
                timestamp=time.time(),
                is_directory=event.is_directory,
            )
            self.callback(file_event)

    def on_moved(self, event: FileSystemEvent) -> None:
        """Handle file/directory move/rename."""
        if hasattr(event, "dest_path"):
            if not event.is_directory and self._should_process(event.dest_path):
                file_event = FileEvent(
                    event_type=FileEventType.MOVED,
                    file_path=Path(event.dest_path),
                    timestamp=time.time(),
                    is_directory=event.is_directory,
                    metadata={"src_path": event.src_path},
                )
                self.callback(file_event)


class FileWatcher:
    """
    Watches file system for changes and provides debounced event stream.

    Filters and aggregates file system events to reduce noise and provide
    meaningful signals for intent prediction.
    """

    def __init__(
        self,
        watch_path: str | Path,
        debounce_seconds: float = 0.5,
        window_size: int = 50,
        file_extensions: set[str] | None = None,
    ) -> None:
        """
        Initialize FileWatcher.

        Args:
            watch_path: Path to directory to watch
            debounce_seconds: Time to wait before processing events
            window_size: Number of events to keep in history
            file_extensions: File extensions to watch
        """
        self.watch_path = Path(watch_path)
        self.debounce_seconds = debounce_seconds
        self.window_size = window_size

        # Event storage
        self.event_queue: Deque[FileEvent] = deque(maxlen=window_size)
        self.recent_events: dict[Path, FileEvent] = {}
        self.event_counts: dict[FileEventType, int] = defaultdict(int)

        # Callbacks
        self.event_callbacks: list[Callable[[FileEvent], None]] = []

        # Watchdog setup
        self.observer = Observer()
        self.event_handler = FileWatcherEventHandler(
            callback=self._handle_event,
            file_extensions=file_extensions,
        )

    def _handle_event(self, event: FileEvent) -> None:
        """
        Process incoming file event with debouncing.

        Args:
            event: File event to process
        """
        # Debounce: check if we recently saw event for same file
        if event.file_path in self.recent_events:
            last_event = self.recent_events[event.file_path]
            time_diff = event.timestamp - last_event.timestamp

            # If same event type within debounce window, skip
            if (
                time_diff < self.debounce_seconds
                and event.event_type == last_event.event_type
            ):
                return

        # Store event
        self.event_queue.append(event)
        self.recent_events[event.file_path] = event
        self.event_counts[event.event_type] += 1

        # Notify callbacks
        for callback in self.event_callbacks:
            callback(event)

    def register_callback(self, callback: Callable[[FileEvent], None]) -> None:
        """
        Register callback to be called on new events.

        Args:
            callback: Function to call with FileEvent
        """
        self.event_callbacks.append(callback)

    def start(self) -> None:
        """Start watching file system."""
        self.observer.schedule(
            self.event_handler,
            str(self.watch_path),
            recursive=True,
        )
        self.observer.start()

    def stop(self) -> None:
        """Stop watching file system."""
        self.observer.stop()
        self.observer.join()

    def get_recent_events(self, limit: int | None = None) -> list[FileEvent]:
        """
        Get recent events from the queue.

        Args:
            limit: Maximum number of events to return

        Returns:
            List of recent FileEvents
        """
        events = list(self.event_queue)
        if limit:
            return events[-limit:]
        return events

    def get_events_by_type(self, event_type: FileEventType) -> list[FileEvent]:
        """
        Get all events of a specific type.

        Args:
            event_type: Type of events to retrieve

        Returns:
            List of FileEvents of specified type
        """
        return [e for e in self.event_queue if e.event_type == event_type]

    def get_event_summary(self) -> dict[str, int]:
        """
        Get summary statistics of events.

        Returns:
            Dictionary with event type counts
        """
        return {
            "created": self.event_counts[FileEventType.CREATED],
            "modified": self.event_counts[FileEventType.MODIFIED],
            "deleted": self.event_counts[FileEventType.DELETED],
            "moved": self.event_counts[FileEventType.MOVED],
            "total": len(self.event_queue),
        }

    def clear_history(self) -> None:
        """Clear all stored events."""
        self.event_queue.clear()
        self.recent_events.clear()
        self.event_counts.clear()
