"""Base classes for generators."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class GenerationResult:
    """Result of a generation operation."""

    output: str
    confidence: float
    latency_ms: float
    metadata: dict[str, Any]


class Generator(ABC):
    """Abstract base class for all generators."""

    @abstractmethod
    def generate(self, query: str, context: dict[str, Any] | None = None) -> GenerationResult:
        """
        Generate output for a query.

        Args:
            query: Input query string
            context: Optional context information

        Returns:
            GenerationResult with output and metadata
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the generator is available and ready."""
        pass
