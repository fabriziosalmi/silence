"""Distributed cache layer for Silence."""

try:
    from .distributed_cache import DistributedCache, CacheEntry

    __all__ = ["DistributedCache", "CacheEntry"]
except ImportError:
    # Redis not installed, provide mock classes for development
    __all__ = []
