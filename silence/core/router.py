"""
Router component - decides which generation level (L0/L1/L2) to use for each query.
"""

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any

from sentence_transformers import SentenceTransformer

if TYPE_CHECKING:
    import numpy as np


class GenerationLevel(Enum):
    """Available generation levels in the system."""

    L0_DETERMINISTIC = "l0_deterministic"
    L1_TEMPLATE = "l1_template"
    L2_LLM = "l2_llm"


@dataclass
class RoutingDecision:
    """Result of routing decision."""

    level: GenerationLevel
    confidence: float
    reasoning: str
    metadata: dict[str, Any]


class ConfidenceScorer:
    """Scores confidence for routing decisions."""

    def __init__(self, embedding_model: SentenceTransformer) -> None:
        self.embedding_model = embedding_model
        self.cache_embeddings: dict[str, np.ndarray] = {}

    def score(self, query: str, context: dict[str, Any]) -> float:
        """
        Calculate confidence score for a query.

        Args:
            query: Input query string
            context: Additional context information

        Returns:
            Confidence score between 0 and 1
        """
        # TODO: Implement actual confidence scoring logic using embeddings
        # query_embedding = self.embedding_model.encode(query, convert_to_numpy=True)
        # For now, return a placeholder based on query length
        base_confidence = min(len(query) / 100.0, 1.0)

        return base_confidence


class Router:
    """
    Routes queries to appropriate generation level based on confidence scoring.

    The router analyzes the query and context to determine the most appropriate
    generation level (L0/L1/L2) that can handle the request efficiently.
    """

    def __init__(
        self,
        embedding_model_name: str = "all-MiniLM-L6-v2",
        l0_threshold: float = 0.8,
        l1_threshold: float = 0.6,
    ) -> None:
        """
        Initialize the Router.

        Args:
            embedding_model_name: Name of the sentence transformer model
            l0_threshold: Confidence threshold for L0 (deterministic)
            l1_threshold: Confidence threshold for L1 (template)
        """
        self.embedding_model = SentenceTransformer(embedding_model_name)
        self.confidence_scorer = ConfidenceScorer(self.embedding_model)
        self.l0_threshold = l0_threshold
        self.l1_threshold = l1_threshold

    def route(self, query: str, context: dict[str, Any] | None = None) -> RoutingDecision:
        """
        Determine the appropriate generation level for a query.

        Args:
            query: Input query string
            context: Optional context information

        Returns:
            RoutingDecision with level, confidence, and reasoning
        """
        ctx = context or {}
        confidence = self.confidence_scorer.score(query, ctx)

        if confidence >= self.l0_threshold:
            return RoutingDecision(
                level=GenerationLevel.L0_DETERMINISTIC,
                confidence=confidence,
                reasoning="High confidence pattern match - using deterministic layer",
                metadata={"query_length": len(query)},
            )
        elif confidence >= self.l1_threshold:
            return RoutingDecision(
                level=GenerationLevel.L1_TEMPLATE,
                confidence=confidence,
                reasoning="Medium confidence - using template layer",
                metadata={"query_length": len(query)},
            )
        else:
            return RoutingDecision(
                level=GenerationLevel.L2_LLM,
                confidence=confidence,
                reasoning="Low confidence - escalating to LLM layer",
                metadata={"query_length": len(query)},
            )

    def update_thresholds(self, l0_threshold: float, l1_threshold: float) -> None:
        """
        Update confidence thresholds for routing.

        Args:
            l0_threshold: New threshold for L0
            l1_threshold: New threshold for L1
        """
        self.l0_threshold = l0_threshold
        self.l1_threshold = l1_threshold
