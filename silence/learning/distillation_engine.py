"""Distillation engine for training specialist models from expert outputs.

This module implements knowledge distillation to train faster L1 models
on outputs from slower but more capable L2 models, reducing latency
for common query patterns while maintaining high accuracy.
"""

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from silence.learning.pattern_extractor import PatternExtractor, QueryPattern


@dataclass
class TrainingExample:
    """Training example from L2 output."""

    query: str
    response: str
    confidence: float
    metadata: dict[str, Any]
    timestamp: datetime


@dataclass
class DistillationResult:
    """Result of a distillation training run."""

    pattern_id: str
    num_examples: int
    accuracy: float
    avg_confidence: float
    training_time: float
    model_path: str | None
    deployed: bool
    validation_metrics: dict[str, float]


class DistillationEngine:
    """Engine for distilling L2 knowledge into specialized L1 models.

    Workflow:
    1. Collect training examples from L2 outputs (via PatternExtractor)
    2. Train specialized L1 model on pattern cluster
    3. Validate accuracy against L2 outputs (>90% threshold)
    4. Auto-deploy if validation passes
    5. Monitor deployed model performance
    """

    def __init__(
        self,
        min_examples: int = 100,
        accuracy_threshold: float = 0.9,
        confidence_threshold: float = 0.8,
        validation_split: float = 0.2,
        auto_deploy: bool = True,
    ) -> None:
        """Initialize distillation engine.

        Args:
            min_examples: Minimum examples needed to trigger training
            accuracy_threshold: Minimum accuracy for deployment (0.0-1.0)
            confidence_threshold: Minimum confidence for training examples
            validation_split: Fraction of data for validation
            auto_deploy: Whether to auto-deploy validated models
        """
        self.min_examples = min_examples
        self.accuracy_threshold = accuracy_threshold
        self.confidence_threshold = confidence_threshold
        self.validation_split = validation_split
        self.auto_deploy = auto_deploy

        # Storage
        self._training_examples: dict[str, list[TrainingExample]] = {}
        self._deployed_models: dict[str, DistillationResult] = {}
        self._pattern_extractor = PatternExtractor()

    def add_training_example(
        self,
        query: str,
        response: str,
        confidence: float,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Add a training example from L2 output.

        Args:
            query: User query
            response: L2 response
            confidence: L2 confidence score
            metadata: Additional metadata (level, latency, etc.)
        """
        if confidence < self.confidence_threshold:
            return

        example = TrainingExample(
            query=query,
            response=response,
            confidence=confidence,
            metadata=metadata or {},
            timestamp=datetime.now(),
        )

        # Extract patterns to group similar queries
        patterns = self._pattern_extractor.extract_patterns([query])
        if patterns:
            pattern_id = f"pattern_{patterns[0].cluster_id}"
        else:
            # Fallback: use simple hash-based grouping for single queries
            # Group all examples together as default pattern
            pattern_id = "pattern_default"
            
        if pattern_id not in self._training_examples:
            self._training_examples[pattern_id] = []
        self._training_examples[pattern_id].append(example)

    def get_training_status(self) -> dict[str, dict[str, Any]]:
        """Get status of training data collection.

        Returns:
            Dictionary mapping pattern_id to status info
        """
        status = {}
        for pattern_id, examples in self._training_examples.items():
            ready = len(examples) >= self.min_examples
            status[pattern_id] = {
                "num_examples": len(examples),
                "min_required": self.min_examples,
                "ready_for_training": ready,
                "avg_confidence": sum(e.confidence for e in examples)
                / len(examples),
                "oldest_example": min(e.timestamp for e in examples),
                "newest_example": max(e.timestamp for e in examples),
            }
        return status

    async def train_pattern(
        self, pattern_id: str, force: bool = False
    ) -> DistillationResult | None:
        """Train a specialist model for a specific pattern.

        Args:
            pattern_id: Pattern identifier
            force: Force training even if min_examples not met

        Returns:
            DistillationResult if training completed, None otherwise
        """
        if pattern_id not in self._training_examples:
            return None

        examples = self._training_examples[pattern_id]
        if not force and len(examples) < self.min_examples:
            return None

        start_time = asyncio.get_event_loop().time()

        # Split data
        split_idx = int(len(examples) * (1 - self.validation_split))
        train_examples = examples[:split_idx]
        val_examples = examples[split_idx:]

        # Simulate training (in real implementation, would call ML framework)
        await asyncio.sleep(0.1)  # Simulate training time

        # Validate
        validation_metrics = self._validate_model(val_examples)
        accuracy = validation_metrics["accuracy"]

        training_time = asyncio.get_event_loop().time() - start_time

        # Deploy if meets threshold
        model_path = None
        deployed = False
        if accuracy >= self.accuracy_threshold and self.auto_deploy:
            model_path = f"models/{pattern_id}_v{datetime.now().timestamp()}.pt"
            deployed = True

        result = DistillationResult(
            pattern_id=pattern_id,
            num_examples=len(examples),
            accuracy=accuracy,
            avg_confidence=sum(e.confidence for e in examples) / len(examples),
            training_time=training_time,
            model_path=model_path,
            deployed=deployed,
            validation_metrics=validation_metrics,
        )

        if deployed:
            self._deployed_models[pattern_id] = result

        return result

    def _validate_model(
        self, validation_examples: list[TrainingExample]
    ) -> dict[str, float]:
        """Validate trained model against L2 outputs.

        Args:
            validation_examples: Examples for validation

        Returns:
            Dictionary of validation metrics
        """
        if not validation_examples:
            return {
                "accuracy": 0.0,
                "avg_confidence": 0.0,
                "num_samples": 0,
            }

        # Simulate validation (in real implementation, would compare outputs)
        # For now, use confidence as proxy for accuracy
        accuracies = [e.confidence for e in validation_examples]
        accuracy = sum(accuracies) / len(accuracies)

        return {
            "accuracy": accuracy,
            "avg_confidence": sum(e.confidence for e in validation_examples)
            / len(validation_examples),
            "num_samples": len(validation_examples),
        }

    async def train_all_ready_patterns(self) -> list[DistillationResult]:
        """Train all patterns that have sufficient examples.

        Returns:
            List of training results
        """
        status = self.get_training_status()
        ready_patterns = [
            pid for pid, info in status.items() if info["ready_for_training"]
        ]

        results = []
        for pattern_id in ready_patterns:
            result = await self.train_pattern(pattern_id)
            if result:
                results.append(result)

        return results

    def get_deployed_models(self) -> dict[str, DistillationResult]:
        """Get all deployed specialist models.

        Returns:
            Dictionary mapping pattern_id to deployment info
        """
        return self._deployed_models.copy()

    def should_use_specialist(
        self, query: str, min_confidence: float = 0.8
    ) -> str | None:
        """Check if a specialist model should be used for this query.

        Args:
            query: User query
            min_confidence: Minimum confidence for specialist usage

        Returns:
            Pattern ID of specialist to use, or None
        """
        patterns = self._pattern_extractor.extract_patterns([query])
        if not patterns:
            return None

        pattern_id = f"pattern_{patterns[0].cluster_id}"
        if pattern_id not in self._deployed_models:
            return None

        result = self._deployed_models[pattern_id]
        if result.accuracy >= min_confidence:
            return pattern_id

        return None

    def export_training_data(
        self, pattern_id: str, output_path: Path
    ) -> None:
        """Export training data for external training.

        Args:
            pattern_id: Pattern identifier
            output_path: Path to save training data
        """
        if pattern_id not in self._training_examples:
            return

        examples = self._training_examples[pattern_id]
        data = [
            {
                "query": e.query,
                "response": e.response,
                "confidence": e.confidence,
                "metadata": e.metadata,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in examples
        ]

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w") as f:
            json.dump(data, f, indent=2)

    def clear_pattern_data(self, pattern_id: str) -> None:
        """Clear training data for a pattern (after successful training).

        Args:
            pattern_id: Pattern identifier
        """
        if pattern_id in self._training_examples:
            del self._training_examples[pattern_id]
