"""Proactive inference components."""

from silence.proactive.context_aggregator import AggregatedContext, ContextAggregator
from silence.proactive.intent_predictor import IntentPrediction, IntentPredictor
from silence.proactive.observers.file_watcher import FileWatcher
from silence.proactive.preemptive_generator import (
    CachedResponse,
    PreemptiveGenerator,
)

__all__ = [
    "AggregatedContext",
    "CachedResponse",
    "ContextAggregator",
    "FileWatcher",
    "IntentPrediction",
    "IntentPredictor",
    "PreemptiveGenerator",
]
