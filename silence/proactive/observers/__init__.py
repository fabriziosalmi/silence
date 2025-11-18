"""Observer components for workspace monitoring."""

from silence.proactive.observers.file_watcher import FileEvent, FileEventType, FileWatcher

__all__ = [
    "FileWatcher",
    "FileEvent",
    "FileEventType",
]
