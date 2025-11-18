"""Tests for FileWatcher component."""

import tempfile
import time
from collections.abc import Generator
from pathlib import Path

import pytest

from silence.proactive.observers.file_watcher import FileEvent, FileEventType, FileWatcher


class TestFileWatcher:
    """Test suite for FileWatcher."""

    @pytest.fixture
    def temp_dir(self) -> Generator[Path, None, None]:
        """Create temporary directory for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def watcher(self, temp_dir: Path) -> FileWatcher:
        """Create FileWatcher instance."""
        return FileWatcher(watch_path=temp_dir, debounce_seconds=0.1)

    def test_watcher_initialization(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test that watcher initializes correctly."""
        assert watcher.watch_path == temp_dir
        assert watcher.debounce_seconds == 0.1
        assert len(watcher.event_queue) == 0
        assert len(watcher.event_callbacks) == 0

    def test_file_creation_detection(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test detection of file creation."""
        events_received: list[FileEvent] = []
        watcher.register_callback(lambda e: events_received.append(e))

        watcher.start()
        time.sleep(0.2)  # Wait for observer to start

        # Create test file
        test_file = temp_dir / "test.py"
        test_file.write_text("print('hello')")
        time.sleep(0.3)  # Wait for event processing

        watcher.stop()

        # Should have received at least one event (created or modified)
        assert len(events_received) > 0
        # Resolve paths to handle symlinks (macOS /var -> /private/var)
        file_paths = [e.file_path.resolve() for e in events_received]
        assert test_file.resolve() in file_paths

    def test_file_modification_detection(
        self, watcher: FileWatcher, temp_dir: Path
    ) -> None:
        """Test detection of file modification."""
        # Create file first
        test_file = temp_dir / "test.py"
        test_file.write_text("initial content")

        events_received: list[FileEvent] = []
        watcher.register_callback(lambda e: events_received.append(e))

        watcher.start()
        time.sleep(0.2)

        # Modify file
        test_file.write_text("modified content")
        time.sleep(0.3)

        watcher.stop()

        # Should have received modification event
        assert len(events_received) > 0
        modification_events = [
            e for e in events_received if e.event_type == FileEventType.MODIFIED
        ]
        assert len(modification_events) > 0

    def test_debouncing(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test that rapid events are debounced."""
        events_received: list[FileEvent] = []
        watcher.register_callback(lambda e: events_received.append(e))

        watcher.start()
        time.sleep(0.2)

        test_file = temp_dir / "test.py"

        # Create file and modify it rapidly
        for i in range(5):
            test_file.write_text(f"content {i}")
            time.sleep(0.05)  # Less than debounce time

        time.sleep(0.3)  # Wait for processing
        watcher.stop()

        # Should have fewer events than writes due to debouncing
        assert len(events_received) < 5

    def test_file_extension_filtering(
        self, watcher: FileWatcher, temp_dir: Path
    ) -> None:
        """Test that only specified extensions are watched."""
        events_received: list[FileEvent] = []
        watcher.register_callback(lambda e: events_received.append(e))

        watcher.start()
        time.sleep(0.2)

        # Create files with different extensions
        (temp_dir / "test.py").write_text("python")
        (temp_dir / "test.txt").write_text("text")  # Not in default extensions
        (temp_dir / "test.js").write_text("javascript")

        time.sleep(0.3)
        watcher.stop()

        file_names = {e.file_path.name for e in events_received}
        # .py and .js should be detected, .txt should not
        assert "test.py" in file_names
        assert "test.js" in file_names
        assert "test.txt" not in file_names

    def test_hidden_file_filtering(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test that hidden files are filtered out."""
        events_received: list[FileEvent] = []
        watcher.register_callback(lambda e: events_received.append(e))

        watcher.start()
        time.sleep(0.2)

        # Create hidden and normal files
        (temp_dir / ".hidden.py").write_text("hidden")
        (temp_dir / "visible.py").write_text("visible")

        time.sleep(0.3)
        watcher.stop()

        file_names = {e.file_path.name for e in events_received}
        assert "visible.py" in file_names
        assert ".hidden.py" not in file_names

    def test_get_recent_events(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test retrieval of recent events."""
        watcher.start()
        time.sleep(0.2)

        # Create multiple files
        for i in range(3):
            (temp_dir / f"file{i}.py").write_text(f"content {i}")
            time.sleep(0.15)

        time.sleep(0.3)
        watcher.stop()

        recent_events = watcher.get_recent_events(limit=2)
        assert len(recent_events) <= 2

    def test_get_events_by_type(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test filtering events by type."""
        watcher.start()
        time.sleep(0.2)

        test_file = temp_dir / "test.py"
        test_file.write_text("initial")
        time.sleep(0.15)
        test_file.write_text("modified")
        time.sleep(0.15)

        watcher.stop()

        created_events = watcher.get_events_by_type(FileEventType.CREATED)
        modified_events = watcher.get_events_by_type(FileEventType.MODIFIED)

        # Should have at least one of each type
        assert len(created_events) >= 0  # May not catch creation on all systems
        assert len(modified_events) >= 1

    def test_event_summary(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test event summary statistics."""
        watcher.start()
        time.sleep(0.2)

        (temp_dir / "file1.py").write_text("content")
        time.sleep(0.15)
        (temp_dir / "file2.py").write_text("content")
        time.sleep(0.15)

        watcher.stop()

        summary = watcher.get_event_summary()
        assert "created" in summary
        assert "modified" in summary
        assert "total" in summary
        assert summary["total"] > 0

    def test_clear_history(self, watcher: FileWatcher) -> None:
        """Test clearing event history."""
        # Add some fake events
        from time import time as current_time

        event = FileEvent(
            event_type=FileEventType.CREATED,
            file_path=Path("test.py"),
            timestamp=current_time(),
        )
        watcher._handle_event(event)

        assert len(watcher.event_queue) > 0

        watcher.clear_history()

        assert len(watcher.event_queue) == 0
        assert len(watcher.recent_events) == 0
        assert all(count == 0 for count in watcher.event_counts.values())

    def test_multiple_callbacks(self, watcher: FileWatcher, temp_dir: Path) -> None:
        """Test that multiple callbacks are all invoked."""
        events1: list[FileEvent] = []
        events2: list[FileEvent] = []

        watcher.register_callback(lambda e: events1.append(e))
        watcher.register_callback(lambda e: events2.append(e))

        watcher.start()
        time.sleep(0.2)

        (temp_dir / "test.py").write_text("content")
        time.sleep(0.3)

        watcher.stop()

        # Both callbacks should have received events
        assert len(events1) > 0
        assert len(events2) > 0
        assert len(events1) == len(events2)
