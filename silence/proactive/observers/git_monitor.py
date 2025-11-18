"""Git repository monitor for detecting development patterns.

Monitors git operations to understand:
- Branch switching (feature work vs bug fixes)
- Commit patterns (frequency, size, message intent)
- Merge/rebase operations
- Stash operations (context switching)
"""

import logging
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class GitEventType(Enum):
    """Types of git events we monitor."""

    COMMIT = "commit"
    BRANCH_SWITCH = "branch_switch"
    MERGE = "merge"
    REBASE = "rebase"
    STASH = "stash"
    PULL = "pull"
    PUSH = "push"
    CONFLICT = "conflict"


@dataclass
class GitEvent:
    """Git repository event."""

    event_type: GitEventType
    timestamp: datetime
    branch: str
    commit_hash: Optional[str] = None
    commit_message: Optional[str] = None
    files_changed: int = 0
    insertions: int = 0
    deletions: int = 0
    author: Optional[str] = None


class GitMonitor:
    """Monitor git repository for development patterns."""

    def __init__(self, repo_path: Path):
        """Initialize git monitor.

        Args:
            repo_path: Path to git repository
        """
        self.repo_path = Path(repo_path)
        self._last_commit_hash: Optional[str] = None
        self._last_branch: Optional[str] = None
        self._events: list[GitEvent] = []

        # Validate git repo
        if not (self.repo_path / ".git").exists():
            raise ValueError(f"Not a git repository: {repo_path}")

        logger.info(f"Initialized GitMonitor for {repo_path}")

    def _run_git(self, *args: str) -> str:
        """Run git command and return output.

        Args:
            *args: Git command arguments

        Returns:
            Command output as string
        """
        try:
            result = subprocess.run(
                ["git", "-C", str(self.repo_path), *args],
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            logger.error(f"Git command failed: {e}")
            return ""

    def get_current_branch(self) -> str:
        """Get current git branch.

        Returns:
            Current branch name
        """
        return self._run_git("rev-parse", "--abbrev-ref", "HEAD")

    def get_last_commit(self) -> Optional[GitEvent]:
        """Get last commit information.

        Returns:
            GitEvent for last commit or None
        """
        commit_hash = self._run_git("rev-parse", "HEAD")
        if not commit_hash:
            return None

        # Get commit details
        commit_info = self._run_git(
            "show",
            "--format=%H%n%s%n%an%n%ai",
            "--shortstat",
            commit_hash,
        )

        if not commit_info:
            return None

        lines = commit_info.split("\n")
        if len(lines) < 4:
            return None

        hash_val = lines[0]
        message = lines[1]
        author = lines[2]
        timestamp_str = lines[3]

        # Parse timestamp
        try:
            timestamp = datetime.fromisoformat(timestamp_str.replace(" ", "T", 1))
        except Exception:
            timestamp = datetime.now()

        # Parse stats (e.g., "2 files changed, 10 insertions(+), 5 deletions(-)")
        files_changed = 0
        insertions = 0
        deletions = 0

        for line in lines[4:]:
            if "file" in line and "changed" in line:
                match = re.search(r"(\d+) file", line)
                if match:
                    files_changed = int(match.group(1))

                match = re.search(r"(\d+) insertion", line)
                if match:
                    insertions = int(match.group(1))

                match = re.search(r"(\d+) deletion", line)
                if match:
                    deletions = int(match.group(1))

        return GitEvent(
            event_type=GitEventType.COMMIT,
            timestamp=timestamp,
            branch=self.get_current_branch(),
            commit_hash=hash_val,
            commit_message=message,
            files_changed=files_changed,
            insertions=insertions,
            deletions=deletions,
            author=author,
        )

    def check_for_changes(self) -> list[GitEvent]:
        """Check for new git events since last check.

        Returns:
            List of new git events
        """
        events = []

        # Check for branch switch
        current_branch = self.get_current_branch()
        if self._last_branch and current_branch != self._last_branch:
            events.append(
                GitEvent(
                    event_type=GitEventType.BRANCH_SWITCH,
                    timestamp=datetime.now(),
                    branch=current_branch,
                )
            )
            logger.info(f"Branch switch detected: {self._last_branch} -> {current_branch}")

        self._last_branch = current_branch

        # Check for new commits
        last_commit = self.get_last_commit()
        if last_commit:
            if self._last_commit_hash != last_commit.commit_hash:
                events.append(last_commit)
                self._last_commit_hash = last_commit.commit_hash
                logger.info(f"New commit detected: {last_commit.commit_message}")

        # Store events
        self._events.extend(events)

        return events

    def get_commit_intent(self, commit_message: str) -> str:
        """Infer intent from commit message.

        Args:
            commit_message: Commit message

        Returns:
            Intent category (feat/fix/docs/test/refactor/chore)
        """
        message_lower = commit_message.lower()

        # Conventional commits pattern
        patterns = {
            "feat": r"^feat(\(.+\))?:",
            "fix": r"^fix(\(.+\))?:",
            "docs": r"^docs(\(.+\))?:",
            "test": r"^test(\(.+\))?:",
            "refactor": r"^refactor(\(.+\))?:",
            "perf": r"^perf(\(.+\))?:",
            "chore": r"^chore(\(.+\))?:",
        }

        for intent, pattern in patterns.items():
            if re.match(pattern, message_lower):
                return intent

        # Fallback to keyword matching
        if any(kw in message_lower for kw in ["add", "implement", "create"]):
            return "feat"
        if any(kw in message_lower for kw in ["fix", "bug", "issue"]):
            return "fix"
        if any(kw in message_lower for kw in ["test", "spec"]):
            return "test"
        if any(kw in message_lower for kw in ["refactor", "restructure"]):
            return "refactor"
        if any(kw in message_lower for kw in ["doc", "readme"]):
            return "docs"

        return "chore"

    def get_recent_events(self, limit: int = 10) -> list[GitEvent]:
        """Get recent git events.

        Args:
            limit: Maximum number of events to return

        Returns:
            List of recent events
        """
        return self._events[-limit:]

    def get_commit_frequency(self, hours: int = 24) -> float:
        """Get commit frequency over time period.

        Args:
            hours: Time period in hours

        Returns:
            Commits per hour
        """
        cutoff = datetime.now().timestamp() - (hours * 3600)
        recent_commits = [
            e for e in self._events
            if e.event_type == GitEventType.COMMIT
            and e.timestamp.timestamp() > cutoff
        ]

        return len(recent_commits) / hours if hours > 0 else 0.0

    def is_merge_in_progress(self) -> bool:
        """Check if a merge is in progress.

        Returns:
            True if merge in progress
        """
        merge_head = self.repo_path / ".git" / "MERGE_HEAD"
        return merge_head.exists()

    def is_rebase_in_progress(self) -> bool:
        """Check if a rebase is in progress.

        Returns:
            True if rebase in progress
        """
        rebase_dir = self.repo_path / ".git" / "rebase-merge"
        rebase_apply = self.repo_path / ".git" / "rebase-apply"
        return rebase_dir.exists() or rebase_apply.exists()

    def get_unstaged_files(self) -> list[str]:
        """Get list of unstaged files.

        Returns:
            List of file paths
        """
        output = self._run_git("diff", "--name-only")
        return [f for f in output.split("\n") if f]

    def get_staged_files(self) -> list[str]:
        """Get list of staged files.

        Returns:
            List of file paths
        """
        output = self._run_git("diff", "--cached", "--name-only")
        return [f for f in output.split("\n") if f]

    def get_branch_type(self, branch: str) -> str:
        """Infer branch type from name.

        Args:
            branch: Branch name

        Returns:
            Branch type (feature/bugfix/hotfix/release/main)
        """
        branch_lower = branch.lower()

        if branch in ["main", "master", "develop"]:
            return "main"
        if branch_lower.startswith("feature/") or branch_lower.startswith("feat/"):
            return "feature"
        if branch_lower.startswith("fix/") or branch_lower.startswith("bugfix/"):
            return "bugfix"
        if branch_lower.startswith("hotfix/"):
            return "hotfix"
        if branch_lower.startswith("release/"):
            return "release"

        return "unknown"

    def get_stats(self) -> dict[str, int]:
        """Get statistics about git activity.

        Returns:
            Dict with event counts by type
        """
        stats = {event_type.value: 0 for event_type in GitEventType}

        for event in self._events:
            stats[event.event_type.value] += 1

        return stats
