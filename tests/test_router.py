"""Tests for the Router component."""

import pytest
from unittest.mock import Mock, patch

from silence.core.router import GenerationLevel, Router


class TestRouter:
    """Test suite for Router."""

    @pytest.fixture
    def router(self) -> Router:
        """Create a Router instance for testing."""
        with patch('silence.core.router.SentenceTransformer'):
            return Router(l0_threshold=0.8, l1_threshold=0.6)

    def test_router_initialization(self, router: Router) -> None:
        """Test that router initializes correctly."""
        assert router.l0_threshold == 0.8
        assert router.l1_threshold == 0.6

    def test_route_high_confidence(self, router: Router, sample_query: str) -> None:
        """Test routing with high confidence returns L0."""
        # Mock high confidence
        router.confidence_scorer.score = lambda q, c: 0.85

        decision = router.route(sample_query)

        assert decision.level == GenerationLevel.L0_DETERMINISTIC
        assert decision.confidence >= 0.8

    def test_route_medium_confidence(self, router: Router, sample_query: str) -> None:
        """Test routing with medium confidence returns L1."""
        # Mock medium confidence
        router.confidence_scorer.score = lambda q, c: 0.7

        decision = router.route(sample_query)

        assert decision.level == GenerationLevel.L1_TEMPLATE
        assert 0.6 <= decision.confidence < 0.8

    def test_route_low_confidence(self, router: Router, sample_query: str) -> None:
        """Test routing with low confidence returns L2."""
        # Mock low confidence
        router.confidence_scorer.score = lambda q, c: 0.3

        decision = router.route(sample_query)

        assert decision.level == GenerationLevel.L2_LLM
        assert decision.confidence < 0.6

    def test_route_with_context(
        self, router: Router, sample_query: str, sample_context: dict
    ) -> None:
        """Test routing with context."""
        decision = router.route(sample_query, sample_context)

        assert decision is not None
        assert decision.level in GenerationLevel
        assert 0.0 <= decision.confidence <= 1.0
        assert decision.reasoning
        assert "query_length" in decision.metadata

    def test_update_thresholds(self, router: Router) -> None:
        """Test updating routing thresholds."""
        router.update_thresholds(0.9, 0.7)

        assert router.l0_threshold == 0.9
        assert router.l1_threshold == 0.7
