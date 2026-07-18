"""SLO (Service Level Objective) monitoring.

Tracks SLOs and alerts when violated:
- Latency SLOs (p99 < 1s)
- Availability SLOs (99.9% uptime)
- Error rate SLOs (<0.1%)
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger(__name__)


class SLOType(Enum):
    """Types of SLOs."""

    LATENCY = "latency"  # Response time
    AVAILABILITY = "availability"  # Uptime percentage
    ERROR_RATE = "error_rate"  # Error percentage
    THROUGHPUT = "throughput"  # Requests per second


@dataclass
class SLO:
    """Service Level Objective definition."""

    name: str
    slo_type: SLOType
    target: float  # Target value
    window_minutes: int  # Time window for evaluation
    threshold: float  # Alert threshold (e.g., 0.95 = alert if <95% of target)


class SLOMonitor:
    """Monitor SLOs and detect violations."""

    def __init__(self, metrics_collector):
        """Initialize SLO monitor.

        Args:
            metrics_collector: MetricsCollector instance
        """
        self.collector = metrics_collector
        self._slos: dict[str, SLO] = {}
        self._violations: list[tuple[str, datetime, str]] = []

        # Default SLOs
        self.add_slo(
            SLO(
                name="p99_latency",
                slo_type=SLOType.LATENCY,
                target=1000.0,  # 1s in ms
                window_minutes=60,
                threshold=0.95,
            )
        )

        self.add_slo(
            SLO(
                name="availability",
                slo_type=SLOType.AVAILABILITY,
                target=99.9,  # 99.9% uptime
                window_minutes=60,
                threshold=0.99,
            )
        )

        self.add_slo(
            SLO(
                name="error_rate",
                slo_type=SLOType.ERROR_RATE,
                target=0.1,  # <0.1% errors
                window_minutes=60,
                threshold=0.95,
            )
        )

        logger.info(f"Initialized SLOMonitor with {len(self._slos)} default SLOs")

    def add_slo(self, slo: SLO) -> None:
        """Add an SLO to monitor.

        Args:
            slo: SLO definition
        """
        self._slos[slo.name] = slo
        logger.info(f"Added SLO: {slo.name} ({slo.slo_type.value})")

    def check_slos(self) -> list[tuple[str, bool, float, str]]:
        """Check all SLOs and detect violations.

        Returns:
            List of (slo_name, is_met, current_value, message) tuples
        """
        results = []

        for slo in self._slos.values():
            is_met, current_value, message = self._check_slo(slo)
            results.append((slo.name, is_met, current_value, message))

            if not is_met:
                self._violations.append((slo.name, datetime.now(), message))
                logger.warning(f"SLO violation: {slo.name} - {message}")

        return results

    def _check_slo(self, slo: SLO) -> tuple[bool, float, str]:
        """Check a single SLO.

        Args:
            slo: SLO to check

        Returns:
            Tuple of (is_met, current_value, message)
        """
        if slo.slo_type == SLOType.LATENCY:
            return self._check_latency_slo(slo)
        elif slo.slo_type == SLOType.AVAILABILITY:
            return self._check_availability_slo(slo)
        elif slo.slo_type == SLOType.ERROR_RATE:
            return self._check_error_rate_slo(slo)
        else:
            return True, 0.0, "Unknown SLO type"

    def _check_latency_slo(self, slo: SLO) -> tuple[bool, float, str]:
        """Check latency SLO.

        Args:
            slo: Latency SLO

        Returns:
            Tuple of (is_met, p99_latency, message)
        """
        percentiles = self.collector.get_histogram_percentiles(
            "query_latency_ms",
            percentiles=[0.99],
        )

        p99 = percentiles.get(0.99, 0.0)
        is_met = p99 <= slo.target

        message = f"P99 latency: {p99:.1f}ms (target: {slo.target:.1f}ms)"
        return is_met, p99, message

    def _check_availability_slo(self, slo: SLO) -> tuple[bool, float, str]:
        """Check availability SLO.

        Args:
            slo: Availability SLO

        Returns:
            Tuple of (is_met, availability_pct, message)
        """
        success_rate = self.collector.get_success_rate()
        availability_pct = success_rate * 100

        is_met = availability_pct >= slo.target

        message = f"Availability: {availability_pct:.2f}% (target: {slo.target}%)"
        return is_met, availability_pct, message

    def _check_error_rate_slo(self, slo: SLO) -> tuple[bool, float, str]:
        """Check error rate SLO.

        Args:
            slo: Error rate SLO

        Returns:
            Tuple of (is_met, error_rate_pct, message)
        """
        success_rate = self.collector.get_success_rate()
        error_rate_pct = (1.0 - success_rate) * 100

        is_met = error_rate_pct <= slo.target

        message = f"Error rate: {error_rate_pct:.2f}% (target: <{slo.target}%)"
        return is_met, error_rate_pct, message

    def get_violations(
        self,
        hours: int = 24,
    ) -> list[tuple[str, datetime, str]]:
        """Get recent SLO violations.

        Args:
            hours: Look back period in hours

        Returns:
            List of (slo_name, timestamp, message) tuples
        """
        cutoff = datetime.now() - timedelta(hours=hours)
        return [(name, ts, msg) for name, ts, msg in self._violations if ts >= cutoff]

    def get_slo_status(self) -> dict[str, dict[str, any]]:
        """Get status of all SLOs.

        Returns:
            Dict mapping SLO name to status dict
        """
        status = {}

        for slo in self._slos.values():
            is_met, current_value, message = self._check_slo(slo)

            status[slo.name] = {
                "type": slo.slo_type.value,
                "target": slo.target,
                "current": current_value,
                "is_met": is_met,
                "message": message,
            }

        return status
