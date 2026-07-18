"""Learning and distillation subsystem."""

from silence.learning.distillation_engine import (
    DistillationEngine,
    DistillationResult,
    TrainingExample,
)
from silence.learning.loop import (
    FeedbackType,
    GenerationLevel,
    LearningLoop,
    QueryLog,
    UserFeedback,
)
from silence.learning.pattern_extractor import FrequentPattern, PatternExtractor, QueryPattern

__all__ = [
    "DistillationEngine",
    "DistillationResult",
    "FeedbackType",
    "FrequentPattern",
    "GenerationLevel",
    "LearningLoop",
    "PatternExtractor",
    "QueryLog",
    "QueryPattern",
    "TrainingExample",
    "UserFeedback",
]
