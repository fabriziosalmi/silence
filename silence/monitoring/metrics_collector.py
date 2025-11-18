"""Metrics collector for tracking system performance.

Collects various metrics:
- Query latency (p50, p90, p99)
- Cache hit rates
- Level distribution (L0/L1/L2 usage)
- Error rates
- Custom business metrics
"""

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional

logger = logging.getLogger(__name__)


class MetricType(Enum):
    """Types of metrics we collect."""

    COUNTER = "counter"  # Monotonically increasing
    GAUGE = "gauge"  # Can go up or down
    HISTOGRAM = "histogram"  # Distribution of values
    SUMMARY = "summary"  # Statistical summary


@dataclass
class Metric:
    """A single metric value."""

    name: str
    value: float
    timestamp: datetime
    labels: dict[str, str] = field(default_factory=dict)
    metric_type: MetricType = MetricType.GAUGE


class MetricsCollector:
    """Collect and aggregate metrics."""

    def __init__(
        self,
        flush_interval_seconds: int = 60,
        histogram_buckets: Optional[list[float]] = None,
    ):
        """Initialize metrics collector.

        Args:
            flush_interval_seconds: How often to flush aggregated metrics
            histogram_buckets: Bucket boundaries for histograms
        """
        self.flush_interval = flush_interval_seconds
        self.histogram_buckets = histogram_buckets or [
            0.001,
            0.005,
            0.01,
            0.025,
            0.05,
            0.1,
            0.25,
            0.5,
            1.0,
            2.5,
            5.0,
            10.0,
        ]

        # Storage
        self._counters: dict[str, float] = defaultdict(float)
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, list[float]] = defaultdict(list)
        self._labels: dict[str, dict[str, str]] = {}

        # Timing
        self._last_flush = datetime.now()

        logger.info(f"Initialized MetricsCollector (flush_interval={flush_interval_seconds}s)")

    def increment_counter(
        self,
        name: str,
        value: float = 1.0,
        labels: Optional[dict[str, str]] = None,
    ) -> None:
        """Increment a counter metric.

        Args:
            name: Metric name
            value: Amount to increment by
            labels: Label dict for this metric
        """
        key = self._make_key(name, labels)
        self._counters[key] += value

        if labels:
            self._labels[key] = labels

    def set_gauge(
        self,
        name: str,
        value: float,
        labels: Optional[dict[str, str]] = None,
    ) -> None:
        """Set a gauge metric value.

        Args:
            name: Metric name
            value: Gauge value
            labels: Label dict for this metric
        """
        key = self._make_key(name, labels)
        self._gauges[key] = value

        if labels:
            self._labels[key] = labels

    def observe_histogram(
        self,
        name: str,
        value: float,
        labels: Optional[dict[str, str]] = None,
    ) -> None:
        """Record a histogram observation.

        Args:
            name: Metric name
            value: Observed value
            labels: Label dict for this metric
        """
        key = self._make_key(name, labels)
        self._histograms[key].append(value)

        if labels:
            self._labels[key] = labels

    def _make_key(self, name: str, labels: Optional[dict[str, str]]) -> str:
        """Create unique key for metric with labels.

        Args:
            name: Metric name
            labels: Labels dict

        Returns:
            Unique key string
        """
        if not labels:
            return name

        label_str = ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
        return f"{name}{{{label_str}}}"

    def get_counter(self, name: str) -> float:
        """Get current counter value.

        Args:
            name: Metric name

        Returns:
            Counter value
        """
        return self._counters.get(name, 0.0)

    def get_gauge(self, name: str) -> Optional[float]:
        """Get current gauge value.

        Args:
            name: Metric name

        Returns:
            Gauge value or None
        """
        return self._gauges.get(name)

    def get_histogram_percentiles(
        self,
        name: str,
        percentiles: list[float] = [0.5, 0.9, 0.95, 0.99],
    ) -> dict[float, float]:
        """Calculate percentiles from histogram.

        Args:
            name: Metric name
            percentiles: List of percentiles (0.0-1.0)

        Returns:
            Dict mapping percentile to value
        """
        values = self._histograms.get(name, [])
        if not values:
            return {p: 0.0 for p in percentiles}

        sorted_values = sorted(values)
        result = {}

        for p in percentiles:
            index = int(len(sorted_values) * p)
            if index >= len(sorted_values):
                index = len(sorted_values) - 1
            result[p] = sorted_values[index]

        return result

    def record_query(
        self,
        query_id: str,
        level: str,
        latency_ms: float,
        success: bool,
        cache_hit: bool = False,
    ) -> None:
        """Record a query execution.

        Args:
            query_id: Unique query ID
            level: Generation level (L0/L1/L2)
            latency_ms: Query latency in milliseconds
            success: Whether query succeeded
            cache_hit: Whether result came from cache
        """
        # Increment counters
        self.increment_counter("queries_total", labels={"level": level})

        if success:
            self.increment_counter("queries_success", labels={"level": level})
        else:
            self.increment_counter("queries_failed", labels={"level": level})

        if cache_hit:
            self.increment_counter("cache_hits", labels={"level": level})
        else:
            self.increment_counter("cache_misses", labels={"level": level})

        # Record latency
        self.observe_histogram(
            "query_latency_ms",
            latency_ms,
            labels={"level": level},
        )

    def record_silence_decision(self, silence_type: str) -> None:
        """Record a silence decision.

        Args:
            silence_type: Type of silence (YES/NO/DUNNO/PROBABLE/WAITING)
        """
        self.increment_counter(
            "silence_decisions",
            labels={"type": silence_type},
        )

    def record_ab_test(self, variant: str, metric_value: float) -> None:
        """Record A/B test metric.

        Args:
            variant: Variant name (control/treatment)
            metric_value: Metric value for this variant
        """
        self.observe_histogram(
            "ab_test_metric",
            metric_value,
            labels={"variant": variant},
        )

    def record_distillation(
        self,
        from_level: str,
        to_level: str,
        accuracy: float,
    ) -> None:
        """Record distillation event.

        Args:
            from_level: Source level
            to_level: Target level
            accuracy: Distilled model accuracy
        """
        self.increment_counter(
            "distillations_total",
            labels={"from": from_level, "to": to_level},
        )

        self.set_gauge(
            "distillation_accuracy",
            accuracy,
            labels={"from": from_level, "to": to_level},
        )

    def get_cache_hit_rate(self, level: Optional[str] = None) -> float:
        """Calculate cache hit rate.

        Args:
            level: Filter by level (None = all levels)

        Returns:
            Hit rate (0.0-1.0)
        """
        if level:
            hits = self._counters.get(f"cache_hits{{level={level}}}", 0)
            misses = self._counters.get(f"cache_misses{{level={level}}}", 0)
        else:
            # Sum across all levels
            hits = sum(v for k, v in self._counters.items() if "cache_hits" in k)
            misses = sum(v for k, v in self._counters.items() if "cache_misses" in k)

        total = hits + misses
        return hits / total if total > 0 else 0.0

    def get_level_distribution(self) -> dict[str, float]:
        """Get percentage of queries per level.

        Returns:
            Dict mapping level to percentage
        """
        totals = {}
        for key, count in self._counters.items():
            if "queries_total" in key:
                # Extract level from key like "queries_total{level=L0}"
                if "level=" in key:
                    level = key.split("level=")[1].rstrip("}")
                    totals[level] = count

        total_queries = sum(totals.values())
        if total_queries == 0:
            return {}

        return {
            level: (count / total_queries) * 100
            for level, count in totals.items()
        }

    def get_success_rate(self, level: Optional[str] = None) -> float:
        """Calculate query success rate.

        Args:
            level: Filter by level (None = all levels)

        Returns:
            Success rate (0.0-1.0)
        """
        if level:
            success = self._counters.get(f"queries_success{{level={level}}}", 0)
            total = self._counters.get(f"queries_total{{level={level}}}", 0)
        else:
            success = sum(v for k, v in self._counters.items() if "queries_success" in k)
            total = sum(v for k, v in self._counters.items() if "queries_total" in k)

        return success / total if total > 0 else 0.0

    def should_flush(self) -> bool:
        """Check if metrics should be flushed.

        Returns:
            True if flush interval has elapsed
        """
        elapsed = (datetime.now() - self._last_flush).total_seconds()
        return elapsed >= self.flush_interval

    def flush(self) -> dict[str, Any]:
        """Flush and return all metrics, then reset histograms.

        Returns:
            Dict with all current metrics
        """
        metrics = {
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {
                name: {
                    "count": len(values),
                    "sum": sum(values),
                    "min": min(values) if values else 0,
                    "max": max(values) if values else 0,
                    "percentiles": self.get_histogram_percentiles(name),
                }
                for name, values in self._histograms.items()
            },
            "timestamp": datetime.now().isoformat(),
        }

        # Reset histograms (but keep counters and gauges)
        self._histograms.clear()
        self._last_flush = datetime.now()

        logger.info("Flushed metrics")
        return metrics

    def get_stats(self) -> dict[str, Any]:
        """Get current statistics without flushing.

        Returns:
            Stats dict
        """
        return {
            "total_counters": len(self._counters),
            "total_gauges": len(self._gauges),
            "total_histograms": len(self._histograms),
            "cache_hit_rate": self.get_cache_hit_rate(),
            "level_distribution": self.get_level_distribution(),
            "success_rate": self.get_success_rate(),
        }
