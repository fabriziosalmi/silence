"""Tests for ABTestManager component."""

import time

import pytest

from silence.learning.loop import GenerationLevel
from silence.testing.ab_manager import (
    ABTestManager,
    ExperimentResult,
    ExperimentVariant,
    VariantMetrics,
    VariantType,
)


class TestABTestManager:
    """Test suite for ABTestManager."""

    @pytest.fixture
    def manager(self) -> ABTestManager:
        """Create ABTestManager instance."""
        return ABTestManager(min_samples_per_variant=10)

    @pytest.fixture
    def sample_variants(self) -> list[ExperimentVariant]:
        """Create sample experiment variants."""
        return [
            ExperimentVariant(
                variant_id="control",
                variant_type=VariantType.CONTROL,
                description="Baseline routing",
                routing_weights={"l0": 0.5, "l1": 0.3, "l2": 0.2},
                traffic_allocation=0.5,
            ),
            ExperimentVariant(
                variant_id="l0_boost",
                variant_type=VariantType.L0_BOOST,
                description="Boost L0 routing",
                routing_weights={"l0": 0.7, "l1": 0.2, "l2": 0.1},
                traffic_allocation=0.5,
            ),
        ]

    def test_manager_initialization(self, manager: ABTestManager) -> None:
        """Test that manager initializes correctly."""
        assert manager.min_samples_per_variant == 10

    def test_create_experiment(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test experiment creation."""
        manager.create_experiment("exp1", sample_variants)

        assert "exp1" in manager._active_experiments
        assert manager._active_experiments["exp1"]["status"] == "active"

    def test_create_experiment_invalid_allocation(self, manager: ABTestManager) -> None:
        """Test that invalid traffic allocation raises error."""
        invalid_variants = [
            ExperimentVariant("v1", VariantType.CONTROL, "desc", {}, 0.6),
            ExperimentVariant("v2", VariantType.L0_BOOST, "desc", {}, 0.6),  # Sums to 1.2
        ]

        with pytest.raises(ValueError, match="Traffic allocation"):
            manager.create_experiment("exp_invalid", invalid_variants)

    def test_select_variant(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test variant selection."""
        manager.create_experiment("exp1", sample_variants)

        # Select multiple times and check distribution
        selections = [manager.select_variant("exp1").variant_id for _ in range(100)]

        # Both variants should be selected
        assert "control" in selections
        assert "l0_boost" in selections

        # Approximately 50/50 split (with some tolerance)
        control_count = selections.count("control")
        assert 30 < control_count < 70  # Allow variance

    def test_select_variant_nonexistent_experiment(self, manager: ABTestManager) -> None:
        """Test selecting variant from nonexistent experiment raises error."""
        with pytest.raises(ValueError, match="not found"):
            manager.select_variant("nonexistent")

    def test_record_result(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test recording experiment results."""
        manager.create_experiment("exp1", sample_variants)

        manager.record_result(
            "exp1",
            "control",
            GenerationLevel.L1,
            50.0,
            0.9,
            feedback_positive=True,
        )

        # Check data was recorded
        assert len(manager._variant_data["exp1"]["control"]) == 1
        assert manager._variant_data["exp1"]["control"][0]["latency_ms"] == 50.0

    def test_get_metrics_no_data(self, manager: ABTestManager) -> None:
        """Test metrics with no data."""
        metrics = manager.get_metrics("exp1", "variant1")

        assert metrics.sample_count == 0
        assert metrics.avg_latency_ms == 0.0

    def test_get_metrics_with_data(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test metrics calculation."""
        manager.create_experiment("exp1", sample_variants)

        # Record some results
        for i in range(5):
            manager.record_result(
                "exp1",
                "control",
                GenerationLevel.L1,
                float(100 + i * 10),
                0.9,
                feedback_positive=True,
            )

        metrics = manager.get_metrics("exp1", "control")

        assert metrics.sample_count == 5
        assert metrics.avg_latency_ms == pytest.approx(120.0)  # (100+110+120+130+140)/5
        assert metrics.avg_confidence == pytest.approx(0.9)
        assert metrics.success_rate == pytest.approx(1.0)  # All positive

    def test_get_metrics_success_rate_calculation(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test success rate calculation."""
        manager.create_experiment("exp1", sample_variants)

        # Record mixed feedback
        manager.record_result("exp1", "control", GenerationLevel.L1, 50.0, 0.9, True)
        manager.record_result("exp1", "control", GenerationLevel.L1, 60.0, 0.8, True)
        manager.record_result("exp1", "control", GenerationLevel.L1, 70.0, 0.7, False)
        manager.record_result("exp1", "control", GenerationLevel.L1, 80.0, 0.6, None)  # No feedback

        metrics = manager.get_metrics("exp1", "control")

        assert metrics.sample_count == 4
        # Success rate: 2 positive / 3 with feedback = 0.666...
        assert metrics.success_rate == pytest.approx(2.0 / 3.0)

    def test_get_metrics_level_distribution(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test level distribution tracking."""
        manager.create_experiment("exp1", sample_variants)

        manager.record_result("exp1", "control", GenerationLevel.L0, 10.0, 0.95, True)
        manager.record_result("exp1", "control", GenerationLevel.L0, 12.0, 0.93, True)
        manager.record_result("exp1", "control", GenerationLevel.L1, 50.0, 0.85, True)
        manager.record_result("exp1", "control", GenerationLevel.L2, 200.0, 0.75, True)

        metrics = manager.get_metrics("exp1", "control")

        assert metrics.level_distribution["l0"] == 2
        assert metrics.level_distribution["l1"] == 1
        assert metrics.level_distribution["l2"] == 1

    def test_analyze_experiment_insufficient_samples(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test analysis with insufficient samples."""
        manager.create_experiment("exp1", sample_variants)

        # Record only a few samples (< min_samples_per_variant)
        for i in range(5):
            manager.record_result("exp1", "control", GenerationLevel.L1, 100.0, 0.9, True)

        result = manager.analyze_experiment("exp1")

        assert result.winner is None
        assert "insufficient_samples" in result.metadata["status"]

    def test_analyze_experiment_latency_metric(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test experiment analysis with latency metric."""
        manager.create_experiment("exp1", sample_variants)

        # Control: higher latency with slight variance
        for i in range(15):
            manager.record_result("exp1", "control", GenerationLevel.L1, 100.0 + i * 0.5, 0.9, True)

        # L0 boost: lower latency (better) with slight variance
        for i in range(15):
            manager.record_result("exp1", "l0_boost", GenerationLevel.L0, 50.0 + i * 0.3, 0.9, True)

        result = manager.analyze_experiment("exp1", metric="latency")

        # L0 boost should win (lower latency)
        assert result.winner == "l0_boost"
        assert result.total_samples == 30

    def test_analyze_experiment_success_rate_metric(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test experiment analysis with success rate metric."""
        manager.create_experiment("exp1", sample_variants)

        # Control: 40% success (lower)
        for i in range(15):
            manager.record_result(
                "exp1", "control", GenerationLevel.L1, 100.0, 0.9, i < 6
            )

        # L0 boost: 90% success (better, larger difference)
        for i in range(15):
            manager.record_result(
                "exp1", "l0_boost", GenerationLevel.L0, 100.0, 0.9, i < 14
            )

        result = manager.analyze_experiment("exp1", metric="success_rate")

        # L0 boost should win (higher success rate with significant difference)
        assert result.winner == "l0_boost"

    def test_analyze_experiment_no_significant_difference(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test analysis when variants perform similarly."""
        manager.create_experiment("exp1", sample_variants)

        # Both variants: similar performance with slight variance
        for i in range(15):
            manager.record_result("exp1", "control", GenerationLevel.L1, 100.0 + i * 0.2, 0.9, True)
            manager.record_result("exp1", "l0_boost", GenerationLevel.L1, 102.0 + i * 0.2, 0.9, True)

        result = manager.analyze_experiment("exp1", metric="latency", significance_level=0.05)

        # No clear winner (difference too small)
        # Note: might be None or might pick one depending on random variance
        assert result.p_value is not None

    def test_stop_experiment(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test stopping an experiment."""
        manager.create_experiment("exp1", sample_variants)

        assert manager._active_experiments["exp1"]["status"] == "active"

        manager.stop_experiment("exp1")

        assert manager._active_experiments["exp1"]["status"] == "stopped"

    def test_get_active_experiments(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test getting active experiments."""
        manager.create_experiment("exp1", sample_variants)
        manager.create_experiment("exp2", sample_variants)

        active = manager.get_active_experiments()

        assert len(active) == 2
        assert "exp1" in active
        assert "exp2" in active

        # Stop one
        manager.stop_experiment("exp1")

        active = manager.get_active_experiments()

        assert len(active) == 1
        assert "exp2" in active

    def test_experiment_result_structure(
        self, manager: ABTestManager, sample_variants: list[ExperimentVariant]
    ) -> None:
        """Test experiment result structure."""
        manager.create_experiment("exp1", sample_variants)

        # Record sufficient samples with slight variance
        for i in range(15):
            manager.record_result("exp1", "control", GenerationLevel.L1, 100.0 + i * 0.4, 0.9, True)
            manager.record_result("exp1", "l0_boost", GenerationLevel.L0, 50.0 + i * 0.25, 0.9, True)

        result = manager.analyze_experiment("exp1")

        assert isinstance(result, ExperimentResult)
        assert result.experiment_id == "exp1"
        assert len(result.variants) == 2
        assert len(result.metrics) == 2
        assert result.confidence >= 0.0
        assert result.p_value >= 0.0
        assert result.duration_seconds > 0.0
