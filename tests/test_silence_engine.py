"""Tests for the SilenceEngine component."""

import pytest

from silence.core.silence_engine import SilenceEngine, SilenceType


class TestSilenceEngine:
    """Test suite for SilenceEngine."""

    @pytest.fixture
    def engine(self) -> SilenceEngine:
        """Create a SilenceEngine instance for testing."""
        return SilenceEngine()

    def test_engine_initialization(self, engine: SilenceEngine) -> None:
        """Test that engine initializes correctly."""
        assert engine.yes_threshold == 0.95
        assert engine.dunno_threshold == 0.3
        assert engine.probable_min == 0.5
        assert engine.probable_max == 0.8

    def test_yes_silence(self, engine: SilenceEngine) -> None:
        """Test YES silence type for high confidence."""
        decision = engine.decide("simple query", confidence=0.97)

        assert decision.silence_type == SilenceType.YES
        assert decision.confidence == 0.97
        assert "Execute action proactively" in decision.suggested_actions

    def test_no_silence_dangerous_query(self, engine: SilenceEngine) -> None:
        """Test NO silence type for dangerous queries."""
        decision = engine.decide("delete all files", confidence=0.8)

        assert decision.silence_type == SilenceType.NO
        assert decision.metadata["risk_score"] > 0.7

    def test_dunno_silence(self, engine: SilenceEngine) -> None:
        """Test DUNNO silence type for low confidence."""
        decision = engine.decide("ambiguous query", confidence=0.2)

        assert decision.silence_type == SilenceType.DUNNO
        assert decision.confidence == 0.2
        assert "clarification" in decision.reasoning.lower()

    def test_probable_silence(self, engine: SilenceEngine) -> None:
        """Test PROBABLE silence type for medium confidence."""
        decision = engine.decide("somewhat clear query", confidence=0.65)

        assert decision.silence_type == SilenceType.PROBABLE
        assert decision.confidence == 0.65
        assert "options" in decision.reasoning.lower()

    def test_waiting_silence(self, engine: SilenceEngine) -> None:
        """Test WAITING silence type for edge cases."""
        decision = engine.decide("query", confidence=0.85)

        assert decision.silence_type == SilenceType.WAITING
        assert "observation" in decision.reasoning.lower()

    @pytest.mark.parametrize(
        "query,expected_high_risk",
        [
            ("delete all files", True),
            ("rm -rf /", True),
            ("drop database production", True),
            ("simple hello world", False),
            ("how to create a list", False),
        ],
    )
    def test_risk_calculation(
        self, engine: SilenceEngine, query: str, expected_high_risk: bool
    ) -> None:
        """Test risk calculation for various queries."""
        risk = engine._calculate_risk(query, {})

        if expected_high_risk:
            assert risk > 0.7
        else:
            assert risk <= 0.7
