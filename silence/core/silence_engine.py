"""
Silence Engine - manages semantic silence states and decisions.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class SilenceType(Enum):
    """Types of semantic silence states."""

    YES = "affirmative_silence"  # High confidence, proceed automatically
    NO = "negative_silence"  # Reject, dangerous or out of scope
    DUNNO = "uncertain_silence"  # Low confidence, need clarification
    PROBABLE = "probabilistic_silence"  # Medium confidence, suggest options
    WAITING = "observational_silence"  # Incomplete pattern, keep observing


@dataclass
class SilenceDecision:
    """Result of silence decision."""

    silence_type: SilenceType
    confidence: float
    reasoning: str
    suggested_actions: list[str]
    metadata: dict[str, Any]


class SilenceEngine:
    """
    Manages semantic silence decisions.

    Determines when NOT responding is the most appropriate response,
    or when to respond with uncertainty/options.
    """

    def __init__(
        self,
        yes_threshold: float = 0.95,
        dunno_threshold: float = 0.3,
        probable_min: float = 0.5,
        probable_max: float = 0.8,
        risk_threshold: float = 0.7,
    ) -> None:
        """
        Initialize the SilenceEngine.

        Args:
            yes_threshold: Confidence above which to auto-proceed
            dunno_threshold: Confidence below which to request clarification
            probable_min: Minimum confidence for probabilistic suggestions
            probable_max: Maximum confidence for probabilistic suggestions
            risk_threshold: Risk score above which to reject
        """
        self.yes_threshold = yes_threshold
        self.dunno_threshold = dunno_threshold
        self.probable_min = probable_min
        self.probable_max = probable_max
        self.risk_threshold = risk_threshold

    def decide(
        self,
        query: str,
        confidence: float,
        context: dict[str, Any] | None = None,
    ) -> SilenceDecision:
        """
        Determine the appropriate silence type for a query.

        Args:
            query: Input query string
            confidence: Confidence score from router
            context: Optional context information

        Returns:
            SilenceDecision with type, reasoning, and suggested actions
        """
        ctx = context or {}
        risk_score = self._calculate_risk(query, ctx)

        # Check for dangerous/high-risk queries first
        if risk_score > self.risk_threshold:
            return SilenceDecision(
                silence_type=SilenceType.NO,
                confidence=confidence,
                reasoning="High risk detected - blocking request",
                suggested_actions=[
                    "Review query for safety concerns",
                    "Request explicit confirmation",
                ],
                metadata={"risk_score": risk_score},
            )

        # High confidence - proceed automatically
        if confidence >= self.yes_threshold:
            return SilenceDecision(
                silence_type=SilenceType.YES,
                confidence=confidence,
                reasoning="Very high confidence - proceeding automatically",
                suggested_actions=["Execute action proactively"],
                metadata={"risk_score": risk_score},
            )

        # Low confidence - need clarification
        if confidence < self.dunno_threshold:
            return SilenceDecision(
                silence_type=SilenceType.DUNNO,
                confidence=confidence,
                reasoning="Insufficient confidence - requesting clarification",
                suggested_actions=["Ask for more context", "Suggest clarifying questions"],
                metadata={"risk_score": risk_score},
            )

        # Medium confidence - offer options
        if self.probable_min <= confidence <= self.probable_max:
            return SilenceDecision(
                silence_type=SilenceType.PROBABLE,
                confidence=confidence,
                reasoning="Medium confidence - offering probable options",
                suggested_actions=["Present top 3 interpretations", "Let user choose"],
                metadata={"risk_score": risk_score},
            )

        # Pattern incomplete - keep observing
        return SilenceDecision(
            silence_type=SilenceType.WAITING,
            confidence=confidence,
            reasoning="Pattern incomplete - continuing observation",
            suggested_actions=["Accumulate more context", "Wait for additional signals"],
            metadata={"risk_score": risk_score},
        )

    def _calculate_risk(self, query: str, context: dict[str, Any]) -> float:
        """
        Calculate risk score for a query.

        Args:
            query: Input query string
            context: Context information

        Returns:
            Risk score between 0 and 1
        """
        # TODO: Implement actual risk calculation
        # Check for dangerous keywords, destructive operations, etc.

        dangerous_keywords = [
            "delete all",
            "remove all",
            "drop database",
            "format",
            "rm -rf",
        ]

        query_lower = query.lower()
        for keyword in dangerous_keywords:
            if keyword in query_lower:
                return 0.9

        return 0.1  # Low risk by default
