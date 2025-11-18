"""Execution monitor for tracking test runs, builds, and command outputs.

Monitors program executions to detect:
- Test failures (identify flaky tests, regression patterns)
- Build errors (compilation, linting, type errors)
- Runtime errors (exceptions, crashes)
- Performance issues (slow tests, memory leaks)
"""

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class ExecutionType(Enum):
    """Types of executions we monitor."""

    TEST = "test"
    BUILD = "build"
    LINT = "lint"
    TYPE_CHECK = "type_check"
    RUN = "run"
    DEPLOY = "deploy"


class ExecutionStatus(Enum):
    """Execution result status."""

    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class ExecutionResult:
    """Result of a program execution."""

    execution_type: ExecutionType
    status: ExecutionStatus
    timestamp: datetime
    duration_ms: float
    command: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    failed_tests: list[str] = None
    error_messages: list[str] = None

    def __post_init__(self):
        """Initialize mutable defaults."""
        if self.failed_tests is None:
            self.failed_tests = []
        if self.error_messages is None:
            self.error_messages = []


class ExecutionMonitor:
    """Monitor program executions and detect patterns."""

    def __init__(self, max_history: int = 100):
        """Initialize execution monitor.

        Args:
            max_history: Maximum number of executions to keep in history
        """
        self.max_history = max_history
        self._history: list[ExecutionResult] = []
        self._flaky_tests: dict[str, int] = {}  # test_name -> failure_count
        self._error_patterns: dict[str, int] = {}  # error_msg -> occurrence_count

        logger.info(f"Initialized ExecutionMonitor with max_history={max_history}")

    def record_execution(
        self,
        execution_type: ExecutionType,
        command: str,
        exit_code: int,
        duration_ms: float,
        stdout: str = "",
        stderr: str = "",
    ) -> ExecutionResult:
        """Record an execution result.

        Args:
            execution_type: Type of execution
            command: Command that was run
            exit_code: Exit code (0 = success)
            duration_ms: Execution duration in milliseconds
            stdout: Standard output
            stderr: Standard error output

        Returns:
            ExecutionResult object
        """
        # Determine status
        if exit_code == 0:
            status = ExecutionStatus.SUCCESS
        elif exit_code == 124:  # timeout exit code
            status = ExecutionStatus.TIMEOUT
        elif exit_code == 130:  # SIGINT (Ctrl+C)
            status = ExecutionStatus.CANCELLED
        else:
            status = ExecutionStatus.FAILURE

        # Parse output for test failures and errors
        failed_tests = self._parse_test_failures(stdout, stderr)
        error_messages = self._parse_error_messages(stdout, stderr)

        # Create result
        result = ExecutionResult(
            execution_type=execution_type,
            status=status,
            timestamp=datetime.now(),
            duration_ms=duration_ms,
            command=command,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            failed_tests=failed_tests,
            error_messages=error_messages,
        )

        # Update history
        self._history.append(result)
        if len(self._history) > self.max_history:
            self._history.pop(0)

        # Update flaky test tracking
        for test in failed_tests:
            self._flaky_tests[test] = self._flaky_tests.get(test, 0) + 1

        # Update error pattern tracking
        for error in error_messages:
            # Normalize error message (remove line numbers, file paths)
            normalized = self._normalize_error(error)
            self._error_patterns[normalized] = (
                self._error_patterns.get(normalized, 0) + 1
            )

        logger.info(
            f"Recorded {execution_type.value} execution: {status.value} "
            f"({duration_ms:.1f}ms, exit_code={exit_code})"
        )

        return result

    def _parse_test_failures(self, stdout: str, stderr: str) -> list[str]:
        """Parse test failures from output.

        Args:
            stdout: Standard output
            stderr: Standard error

        Returns:
            List of failed test names
        """
        failed_tests = []
        output = stdout + "\n" + stderr

        # Pytest format: FAILED tests/test_file.py::TestClass::test_method
        pytest_pattern = r"FAILED\s+([\w/]+\.py::\S+)"
        failed_tests.extend(re.findall(pytest_pattern, output))

        # Unittest format: FAIL: test_method (module.TestClass)
        unittest_pattern = r"FAIL:\s+(\w+)\s+\(([\w.]+)\)"
        for match in re.finditer(unittest_pattern, output):
            test_name = f"{match.group(2)}.{match.group(1)}"
            failed_tests.append(test_name)

        # Jest format: ✕ test description
        jest_pattern = r"✕\s+(.+?)(?:\s+\(|$)"
        failed_tests.extend(re.findall(jest_pattern, output))

        return failed_tests

    def _parse_error_messages(self, stdout: str, stderr: str) -> list[str]:
        """Parse error messages from output.

        Args:
            stdout: Standard output
            stderr: Standard error

        Returns:
            List of error messages
        """
        errors = []
        output = stdout + "\n" + stderr

        # Python tracebacks
        traceback_pattern = r"(\w+Error: .+?)(?:\n|$)"
        errors.extend(re.findall(traceback_pattern, output))

        # TypeScript/JavaScript errors
        ts_pattern = r"error TS\d+: (.+?)(?:\n|$)"
        errors.extend(re.findall(ts_pattern, output))

        # Compilation errors
        compile_pattern = r"error: (.+?)(?:\n|$)"
        errors.extend(re.findall(compile_pattern, output))

        # Linter errors (eslint, ruff, etc.)
        lint_pattern = r"(?:error|Error):\s+(.+?)(?:\n|$)"
        errors.extend(re.findall(lint_pattern, output))

        return errors[:10]  # Limit to first 10 errors

    def _normalize_error(self, error: str) -> str:
        """Normalize error message for pattern matching.

        Args:
            error: Raw error message

        Returns:
            Normalized error message
        """
        # Remove file paths and line numbers
        normalized = re.sub(r"[\w/]+\.py:\d+", "<file>", error)
        normalized = re.sub(r"line \d+", "line <N>", normalized)
        normalized = re.sub(r"\d+", "<N>", normalized)

        return normalized

    def get_recent_failures(self, count: int = 5) -> list[ExecutionResult]:
        """Get recent failed executions.

        Args:
            count: Number of failures to return

        Returns:
            List of failed execution results
        """
        failures = [
            r for r in reversed(self._history)
            if r.status in [ExecutionStatus.FAILURE, ExecutionStatus.ERROR]
        ]
        return failures[:count]

    def get_flaky_tests(self, min_failures: int = 2) -> list[tuple[str, int]]:
        """Get tests that have failed multiple times.

        Args:
            min_failures: Minimum failure count to be considered flaky

        Returns:
            List of (test_name, failure_count) tuples
        """
        flaky = [
            (test, count)
            for test, count in self._flaky_tests.items()
            if count >= min_failures
        ]
        return sorted(flaky, key=lambda x: x[1], reverse=True)

    def get_common_errors(self, min_occurrences: int = 2) -> list[tuple[str, int]]:
        """Get frequently occurring error patterns.

        Args:
            min_occurrences: Minimum occurrences to include

        Returns:
            List of (error_pattern, count) tuples
        """
        common = [
            (error, count)
            for error, count in self._error_patterns.items()
            if count >= min_occurrences
        ]
        return sorted(common, key=lambda x: x[1], reverse=True)

    def get_success_rate(
        self,
        execution_type: Optional[ExecutionType] = None,
        last_n: Optional[int] = None,
    ) -> float:
        """Calculate success rate for executions.

        Args:
            execution_type: Filter by execution type (None = all types)
            last_n: Consider only last N executions

        Returns:
            Success rate (0.0 to 1.0)
        """
        history = self._history[-last_n:] if last_n else self._history

        if execution_type:
            history = [r for r in history if r.execution_type == execution_type]

        if not history:
            return 1.0

        successes = sum(1 for r in history if r.status == ExecutionStatus.SUCCESS)
        return successes / len(history)

    def get_avg_duration(
        self,
        execution_type: Optional[ExecutionType] = None,
    ) -> float:
        """Get average execution duration.

        Args:
            execution_type: Filter by execution type

        Returns:
            Average duration in milliseconds
        """
        history = self._history
        if execution_type:
            history = [r for r in history if r.execution_type == execution_type]

        if not history:
            return 0.0

        return sum(r.duration_ms for r in history) / len(history)

    def is_build_broken(self) -> bool:
        """Check if build is currently broken.

        Returns:
            True if last build/test execution failed
        """
        if not self._history:
            return False

        # Check last test or build execution
        for result in reversed(self._history):
            if result.execution_type in [ExecutionType.TEST, ExecutionType.BUILD]:
                return result.status != ExecutionStatus.SUCCESS

        return False

    def get_failure_trend(self, window: int = 10) -> str:
        """Analyze failure trend.

        Args:
            window: Number of recent executions to analyze

        Returns:
            Trend (improving/stable/degrading)
        """
        if len(self._history) < window:
            return "stable"

        recent = self._history[-window:]
        first_half = recent[: window // 2]
        second_half = recent[window // 2 :]

        first_rate = sum(
            1 for r in first_half if r.status == ExecutionStatus.SUCCESS
        ) / len(first_half)
        second_rate = sum(
            1 for r in second_half if r.status == ExecutionStatus.SUCCESS
        ) / len(second_half)

        if second_rate > first_rate + 0.2:
            return "improving"
        elif second_rate < first_rate - 0.2:
            return "degrading"
        else:
            return "stable"

    def get_stats(self) -> dict[str, any]:
        """Get execution statistics.

        Returns:
            Dict with various stats
        """
        if not self._history:
            return {
                "total_executions": 0,
                "success_rate": 1.0,
                "avg_duration_ms": 0.0,
            }

        return {
            "total_executions": len(self._history),
            "success_rate": self.get_success_rate(),
            "avg_duration_ms": self.get_avg_duration(),
            "test_success_rate": self.get_success_rate(ExecutionType.TEST),
            "build_success_rate": self.get_success_rate(ExecutionType.BUILD),
            "flaky_test_count": len(self.get_flaky_tests()),
            "common_error_count": len(self.get_common_errors()),
            "build_broken": self.is_build_broken(),
            "trend": self.get_failure_trend(),
        }
