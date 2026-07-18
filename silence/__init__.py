"""
Silence - Multi-level AI inference system with semantic zoom and proactive intelligence.
"""

__version__ = "0.1.0"
__author__ = "Silence Team"

# Lazy imports to avoid heavy dependencies at module level
__all__ = [
    "Router",
    "SilenceEngine",
    "SilenceType",
    "__version__",
]


def __getattr__(name: str) -> type:
    """Lazy loading of heavy modules."""
    if name == "Router":
        from silence.core.router import Router

        return Router
    elif name == "SilenceEngine":
        from silence.core.silence_engine import SilenceEngine

        return SilenceEngine
    elif name == "SilenceType":
        from silence.core.silence_engine import SilenceType

        return SilenceType
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
