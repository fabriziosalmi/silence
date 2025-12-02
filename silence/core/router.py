"""
Router component - decides which generation level (L0/L1/L2) to use for each query.
"""

from dataclasses import dataclass
from enum import Enum
import math
import zlib
from typing import TYPE_CHECKING, Any, Optional

from sentence_transformers import SentenceTransformer

from silence.core.generators import (
    GenerationResult,
    L0DeterministicGenerator,
    L1TemplateGenerator,
    L2LLMGenerator,
)
from silence.core.perplexity import PerplexityGuard

if TYPE_CHECKING:
    import numpy as np


class GenerationLevel(Enum):
    """Available generation levels in the system."""

    L0_DETERMINISTIC = "l0_deterministic"
    L1_TEMPLATE = "l1_template"
    L2_LLM = "l2_llm"
    SILENCED = "silenced"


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
        enable_l0: bool = True,
        enable_l1: bool = True,
        enable_l2: bool = False,  # L2 disabled by default (requires model download)
    ) -> None:
        """
        Initialize the Router.

        Args:
            embedding_model_name: Name of the sentence transformer model
            l0_threshold: Confidence threshold for L0 (deterministic)
            l1_threshold: Confidence threshold for L1 (template)
            enable_l0: Whether to enable L0 generator
            enable_l1: Whether to enable L1 generator
            enable_l2: Whether to enable L2 LLM generator (requires model download)
        """
        self.embedding_model = SentenceTransformer(embedding_model_name)
        self.confidence_scorer = ConfidenceScorer(self.embedding_model)
        self.l0_threshold = l0_threshold
        self.l1_threshold = l1_threshold

        # Initialize generators
        self.l0_generator = L0DeterministicGenerator() if enable_l0 else None
        self.l1_generator = L1TemplateGenerator() if enable_l1 else None
        self.l2_generator = L2LLMGenerator() if enable_l2 else None
        
        # Initialize Perplexity Guard
        self.perplexity_guard = PerplexityGuard()
        self.perplexity_threshold = 40.0 # Tuned based on tiny corpus (Normal ~25, Nonsense ~50)

    def calculate_entropy(self, text: str) -> float:
        """Calcola l'entropia di Shannon del testo. Rileva il caos."""
        if not text:
            return 0.0
        prob = [float(text.count(c)) / len(text) for c in dict.fromkeys(list(text))]
        entropy = -sum([p * math.log(p) / math.log(2.0) for p in prob])
        return entropy

    def compression_ratio(self, text: str) -> float:
        """
        Calcola quanto il testo è comprimibile.
        Il linguaggio umano si comprime bene. Il random noise no.
        """
        if not text:
            return 0.0
        compressed = zlib.compress(text.encode())
        return len(compressed) / len(text)

    def route(self, query: str, context: Optional[dict[str, Any]] = None) -> RoutingDecision:
        """
        Determine the appropriate generation level for a query.

        Args:
            query: Input query string
            context: Optional context information

        Returns:
            RoutingDecision with level, confidence, and reasoning
        """
        ctx = context or {}

        # --- NEW DEFENSE LAYER: ENTROPY GUARD (L0.5) ---
        entropy = self.calculate_entropy(query)
        # Threshold: Normal English is 3.5-4.5. High entropy noise is > 4.8.
        if entropy > 4.8:
            return RoutingDecision(
                level=GenerationLevel.SILENCED,
                confidence=1.0,
                reasoning=f"Silenced by Entropy Guard (Entropy: {entropy:.2f})",
                metadata={"entropy": entropy, "query_length": len(query)},
            )

        # --- NEW DEFENSE LAYER: COMPRESSION TRAP (L0.5) ---
        comp_ratio = self.compression_ratio(query)
        if comp_ratio < 0.2:
            return RoutingDecision(
                level=GenerationLevel.SILENCED,
                confidence=1.0,
                reasoning=f"Silenced by Compression Trap (Ratio: {comp_ratio:.2f})",
                metadata={"compression_ratio": comp_ratio, "query_length": len(query)},
            )

        # --- NEW DEFENSE LAYER: PERPLEXITY GUARD (L0.75) ---
        # Detects "grammatically correct nonsense" (Chomsky Paradox)
        perplexity = self.perplexity_guard.calculate_perplexity(query)
        if perplexity > self.perplexity_threshold:
             return RoutingDecision(
                level=GenerationLevel.SILENCED,
                confidence=1.0,
                reasoning=f"Silenced by Perplexity Guard (Perplexity: {perplexity:.2f})",
                metadata={"perplexity": perplexity, "query_length": len(query)},
            )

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

    def generate(self, query: str, context: Optional[dict[str, Any]] = None) -> GenerationResult:
        """
        Route query and generate response using appropriate level.

        This is the main entry point that combines routing + generation.

        Args:
            query: Input query string
            context: Optional context information

        Returns:
            GenerationResult from the selected generator
        """
        # First, check routing decision to catch SILENCED queries
        decision = self.route(query, context)
        if decision.level == GenerationLevel.SILENCED:
            return GenerationResult(
                output="",
                confidence=decision.confidence,
                latency_ms=0.0,
                metadata={
                    "silenced": True,
                    "reasoning": decision.reasoning,
                    **decision.metadata
                },
            )

        # Try L0 first if enabled
        if self.l0_generator and self.l0_generator.is_available():
            result = self.l0_generator.generate(query, context)
            if result.confidence >= self.l0_threshold:
                return result

        # Try L1 if L0 failed or not confident enough
        if self.l1_generator and self.l1_generator.is_available():
            result = self.l1_generator.generate(query, context)
            if result.confidence >= self.l1_threshold:
                return result

        # Fallback to L2 if enabled
        if self.l2_generator and self.l2_generator.is_available():
            return self.l2_generator.generate(query, context)

        # No generator available - return empty result
        return GenerationResult(
            output="No generator available for this query.",
            confidence=0.0,
            latency_ms=0.0,
            metadata={"error": "no_available_generator"},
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
