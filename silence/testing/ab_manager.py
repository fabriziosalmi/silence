"""
A/B Testing Manager - manages routing experiments and variant evaluation.
"""

import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np

from silence.learning.loop import GenerationLevel


class VariantType(Enum):
    """Type of routing variant."""

    CONTROL = "control"  # Baseline routing
    L0_BOOST = "l0_boost"  # Increase L0 probability
    L1_BOOST = "l1_boost"  # Increase L1 probability
    L2_DIRECT = "l2_direct"  # Route more to L2
    CUSTOM = "custom"  # Custom routing weights


@dataclass
class ExperimentVariant:
    """A/B test variant configuration."""

    variant_id: str
    variant_type: VariantType
    description: str
    routing_weights: dict[str, float]  # level -> probability weight
    traffic_allocation: float  # 0.0-1.0, percentage of traffic
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class VariantMetrics:
    """Metrics for a variant."""

    variant_id: str
    sample_count: int
    avg_latency_ms: float
    avg_confidence: float
    success_rate: float  # Positive feedback / total feedback
    level_distribution: dict[str, int]


@dataclass
class ExperimentResult:
    """Results of A/B test experiment."""

    experiment_id: str
    variants: list[ExperimentVariant]
    metrics: dict[str, VariantMetrics]  # variant_id -> metrics
    winner: str | None  # Winning variant_id
    confidence: float  # Statistical confidence (0-1)
    p_value: float  # Statistical significance
    duration_seconds: float
    total_samples: int
    metadata: dict[str, Any]


class ABTestManager:
    """
    Manages A/B testing experiments for routing optimization.

    Features:
    - Traffic splitting across variants
    - Metrics collection (latency, accuracy, level usage)
    - Statistical significance testing (t-test)
    - Auto-promotion of winning variants
    """

    def __init__(self, min_samples_per_variant: int = 100):
        """Initialize ABTestManager.

        Args:
            min_samples_per_variant: Minimum samples before statistical analysis
        """
        self.min_samples_per_variant = min_samples_per_variant
        self._active_experiments: dict[str, dict[str, Any]] = {}
        self._variant_data: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
            lambda: defaultdict(list)
        )

    def create_experiment(
        self,
        experiment_id: str,
        variants: list[ExperimentVariant],
        duration_seconds: float | None = None,
    ) -> None:
        """Create new A/B test experiment.

        Args:
            experiment_id: Unique experiment identifier
            variants: List of variants to test
            duration_seconds: Optional time limit for experiment
        """
        # Validate traffic allocation sums to 1.0
        total_allocation = sum(v.traffic_allocation for v in variants)
        if not (0.99 <= total_allocation <= 1.01):
            raise ValueError(f"Traffic allocation must sum to 1.0, got {total_allocation}")

        self._active_experiments[experiment_id] = {
            "variants": variants,
            "start_time": time.time(),
            "duration_seconds": duration_seconds,
            "status": "active",
        }

    def select_variant(self, experiment_id: str) -> ExperimentVariant:
        """Select variant for incoming request.

        Args:
            experiment_id: Experiment identifier

        Returns:
            Selected variant
        """
        if experiment_id not in self._active_experiments:
            raise ValueError(f"Experiment {experiment_id} not found")

        experiment = self._active_experiments[experiment_id]
        variants = experiment["variants"]

        # Random selection based on traffic allocation
        rand = random.random()
        cumulative = 0.0

        for variant in variants:
            cumulative += variant.traffic_allocation
            if rand <= cumulative:
                return variant

        # Fallback to last variant
        return variants[-1]

    def record_result(
        self,
        experiment_id: str,
        variant_id: str,
        level_used: GenerationLevel,
        latency_ms: float,
        confidence: float,
        feedback_positive: bool | None = None,
    ) -> None:
        """Record result for a variant.

        Args:
            experiment_id: Experiment identifier
            variant_id: Variant identifier
            level_used: Generation level that was used
            latency_ms: Request latency
            confidence: Response confidence
            feedback_positive: User feedback (None if not available yet)
        """
        self._variant_data[experiment_id][variant_id].append(
            {
                "level_used": level_used,
                "latency_ms": latency_ms,
                "confidence": confidence,
                "feedback_positive": feedback_positive,
                "timestamp": time.time(),
            }
        )

    def get_metrics(self, experiment_id: str, variant_id: str) -> VariantMetrics:
        """Get metrics for a variant.

        Args:
            experiment_id: Experiment identifier
            variant_id: Variant identifier

        Returns:
            Calculated metrics
        """
        data = self._variant_data[experiment_id][variant_id]

        if not data:
            return VariantMetrics(
                variant_id=variant_id,
                sample_count=0,
                avg_latency_ms=0.0,
                avg_confidence=0.0,
                success_rate=0.0,
                level_distribution={},
            )

        sample_count = len(data)
        avg_latency = sum(d["latency_ms"] for d in data) / sample_count
        avg_confidence = sum(d["confidence"] for d in data) / sample_count

        # Calculate success rate (only from samples with feedback)
        feedback_samples = [d for d in data if d["feedback_positive"] is not None]
        if feedback_samples:
            success_rate = sum(1 for d in feedback_samples if d["feedback_positive"]) / len(
                feedback_samples
            )
        else:
            success_rate = 0.0

        # Level distribution
        level_counts: dict[str, int] = defaultdict(int)
        for d in data:
            level_counts[d["level_used"].value] += 1

        return VariantMetrics(
            variant_id=variant_id,
            sample_count=sample_count,
            avg_latency_ms=avg_latency,
            avg_confidence=avg_confidence,
            success_rate=success_rate,
            level_distribution=dict(level_counts),
        )

    def analyze_experiment(
        self, experiment_id: str, metric: str = "latency", significance_level: float = 0.05
    ) -> ExperimentResult:
        """Analyze experiment and determine winner.

        Args:
            experiment_id: Experiment identifier
            metric: Metric to optimize ("latency" or "success_rate")
            significance_level: P-value threshold for significance

        Returns:
            Experiment results with winner
        """
        if experiment_id not in self._active_experiments:
            raise ValueError(f"Experiment {experiment_id} not found")

        experiment = self._active_experiments[experiment_id]
        variants = experiment["variants"]

        # Collect metrics for all variants
        metrics_dict = {}
        for variant in variants:
            metrics_dict[variant.variant_id] = self.get_metrics(experiment_id, variant.variant_id)

        # Check if we have enough samples
        min_samples = min(m.sample_count for m in metrics_dict.values())
        if min_samples < self.min_samples_per_variant:
            return ExperimentResult(
                experiment_id=experiment_id,
                variants=variants,
                metrics=metrics_dict,
                winner=None,
                confidence=0.0,
                p_value=1.0,
                duration_seconds=time.time() - experiment["start_time"],
                total_samples=sum(m.sample_count for m in metrics_dict.values()),
                metadata={
                    "status": "insufficient_samples",
                    "min_required": self.min_samples_per_variant,
                },
            )

        # Find best variant by metric
        if metric == "latency":
            # Lower is better
            best_variant_id = min(metrics_dict.items(), key=lambda x: x[1].avg_latency_ms)[0]
        elif metric == "success_rate":
            # Higher is better
            best_variant_id = max(metrics_dict.items(), key=lambda x: x[1].success_rate)[0]
        else:
            raise ValueError(f"Unknown metric: {metric}")

        # Statistical significance test (simplified t-test)
        p_value, confidence = self._calculate_significance(experiment_id, best_variant_id, metric)

        return ExperimentResult(
            experiment_id=experiment_id,
            variants=variants,
            metrics=metrics_dict,
            winner=best_variant_id if p_value < significance_level else None,
            confidence=confidence,
            p_value=p_value,
            duration_seconds=time.time() - experiment["start_time"],
            total_samples=sum(m.sample_count for m in metrics_dict.values()),
            metadata={"metric": metric, "significance_level": significance_level},
        )

    def _calculate_significance(
        self, experiment_id: str, best_variant_id: str, metric: str
    ) -> tuple[float, float]:
        """Calculate statistical significance using t-test.

        Args:
            experiment_id: Experiment identifier
            best_variant_id: ID of best performing variant
            metric: Metric being tested

        Returns:
            (p_value, confidence) tuple
        """
        # Get data for best variant and control (first variant)
        experiment = self._active_experiments[experiment_id]
        control_variant_id = experiment["variants"][0].variant_id

        best_data = self._variant_data[experiment_id][best_variant_id]
        control_data = self._variant_data[experiment_id][control_variant_id]

        if best_variant_id == control_variant_id:
            # Best is control, compare with second variant
            if len(experiment["variants"]) > 1:
                control_data = self._variant_data[experiment_id][
                    experiment["variants"][1].variant_id
                ]
            else:
                return 1.0, 0.0

        # Extract metric values
        if metric == "latency":
            best_values = np.array([d["latency_ms"] for d in best_data])
            control_values = np.array([d["latency_ms"] for d in control_data])
        elif metric == "success_rate":
            # Convert to binary (1 for positive, 0 for negative/None)
            best_values = np.array([1 if d.get("feedback_positive") else 0 for d in best_data])
            control_values = np.array(
                [1 if d.get("feedback_positive") else 0 for d in control_data]
            )
        else:
            return 1.0, 0.0

        # Simplified t-test (using numpy)
        try:
            from scipy import stats

            t_stat, p_value = stats.ttest_ind(best_values, control_values)
            confidence = 1.0 - p_value
        except ImportError:
            # Fallback: simple difference test
            best_mean = np.mean(best_values)
            control_mean = np.mean(control_values)

            if metric == "latency":
                improvement = (control_mean - best_mean) / control_mean if control_mean > 0 else 0
            else:
                improvement = (best_mean - control_mean) / control_mean if control_mean > 0 else 0

            # Simple heuristic: >10% improvement = confident
            if improvement > 0.1:
                p_value = 0.01
                confidence = 0.95
            elif improvement > 0.05:
                p_value = 0.05
                confidence = 0.90
            else:
                p_value = 0.5
                confidence = 0.5

        return float(p_value), float(confidence)

    def stop_experiment(self, experiment_id: str) -> None:
        """Stop an active experiment.

        Args:
            experiment_id: Experiment identifier
        """
        if experiment_id in self._active_experiments:
            self._active_experiments[experiment_id]["status"] = "stopped"

    def get_active_experiments(self) -> list[str]:
        """Get list of active experiment IDs."""
        return [
            exp_id for exp_id, exp in self._active_experiments.items() if exp["status"] == "active"
        ]
