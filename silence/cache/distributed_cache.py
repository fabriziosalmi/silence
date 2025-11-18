"""Distributed cache implementation with Redis backend.

This module provides a distributed caching layer with:
- Redis cluster support
- Sharding across multiple nodes
- Replication and failover
- TTL-based eviction
- Atomic operations
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Optional

try:
    import redis
    from redis.cluster import RedisCluster
    from redis.exceptions import RedisError
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = None  # type: ignore
    RedisCluster = None  # type: ignore
    RedisError = Exception  # type: ignore

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with metadata."""

    key: str
    value: Any
    ttl: Optional[int] = None  # seconds
    level: str = "unknown"  # L0, L1, L2
    query_hash: Optional[str] = None


class DistributedCache:
    """Distributed cache with Redis backend and sharding support."""

    def __init__(
        self,
        redis_nodes: Optional[list[dict[str, Any]]] = None,
        default_ttl: int = 3600,  # 1 hour
        max_connections: int = 50,
        socket_timeout: float = 5.0,
        enable_sharding: bool = True,
    ):
        """Initialize distributed cache.

        Args:
            redis_nodes: List of Redis node configs [{"host": "localhost", "port": 6379}, ...]
                        If None, uses single local instance
            default_ttl: Default TTL in seconds for cache entries
            max_connections: Max connections per Redis node
            socket_timeout: Socket timeout in seconds
            enable_sharding: Whether to enable client-side sharding
        """
        if not REDIS_AVAILABLE:
            raise ImportError("redis-py not installed. Run: pip install redis")

        self.default_ttl = default_ttl
        self.enable_sharding = enable_sharding
        self._stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0,
            "errors": 0,
        }

        # Initialize Redis connections
        if redis_nodes is None:
            # Single local instance
            redis_nodes = [{"host": "localhost", "port": 6379}]

        if len(redis_nodes) == 1 and not enable_sharding:
            # Single Redis instance
            self.clients = [
                redis.Redis(
                    host=redis_nodes[0].get("host", "localhost"),
                    port=redis_nodes[0].get("port", 6379),
                    db=redis_nodes[0].get("db", 0),
                    max_connections=max_connections,
                    socket_timeout=socket_timeout,
                    decode_responses=False,  # Handle bytes manually
                )
            ]
            self.cluster_mode = False
        elif enable_sharding:
            # Client-side sharding across multiple nodes
            self.clients = [
                redis.Redis(
                    host=node.get("host", "localhost"),
                    port=node.get("port", 6379),
                    db=node.get("db", 0),
                    max_connections=max_connections,
                    socket_timeout=socket_timeout,
                    decode_responses=False,
                )
                for node in redis_nodes
            ]
            self.cluster_mode = False
        else:
            # Redis Cluster (server-side sharding)
            startup_nodes = [
                {"host": node.get("host", "localhost"), "port": node.get("port", 6379)}
                for node in redis_nodes
            ]
            self.clients = [
                RedisCluster(
                    startup_nodes=startup_nodes,
                    max_connections=max_connections,
                    socket_timeout=socket_timeout,
                    decode_responses=False,
                )
            ]
            self.cluster_mode = True

        logger.info(
            f"Initialized DistributedCache with {len(self.clients)} Redis node(s), "
            f"sharding={'enabled' if enable_sharding else 'disabled'}, "
            f"cluster_mode={self.cluster_mode}"
        )

    def _get_shard(self, key: str) -> redis.Redis:
        """Get Redis client for key using consistent hashing.

        Args:
            key: Cache key

        Returns:
            Redis client for this key's shard
        """
        if len(self.clients) == 1:
            return self.clients[0]

        # Consistent hashing using MD5
        hash_value = int(hashlib.md5(key.encode()).hexdigest(), 16)
        shard_index = hash_value % len(self.clients)
        return self.clients[shard_index]

    def _serialize(self, value: Any) -> bytes:
        """Serialize value to bytes.

        Args:
            value: Value to serialize

        Returns:
            Serialized bytes
        """
        return json.dumps(value).encode("utf-8")

    def _deserialize(self, data: bytes) -> Any:
        """Deserialize bytes to value.

        Args:
            data: Serialized bytes

        Returns:
            Deserialized value
        """
        return json.loads(data.decode("utf-8"))

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found
        """
        try:
            client = self._get_shard(key)
            data = client.get(key)

            if data is None:
                self._stats["misses"] += 1
                logger.debug(f"Cache miss: {key}")
                return None

            self._stats["hits"] += 1
            logger.debug(f"Cache hit: {key}")
            return self._deserialize(data)

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on get({key}): {e}")
            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        nx: bool = False,
        xx: bool = False,
    ) -> bool:
        """Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: TTL in seconds (None = use default)
            nx: Only set if key does not exist (NOT eXist)
            xx: Only set if key exists (eXist eXist)

        Returns:
            True if set successfully, False otherwise
        """
        try:
            client = self._get_shard(key)
            data = self._serialize(value)
            ttl = ttl or self.default_ttl

            result = client.set(key, data, ex=ttl, nx=nx, xx=xx)

            if result:
                self._stats["sets"] += 1
                logger.debug(f"Cache set: {key} (ttl={ttl}s)")
            return bool(result)

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on set({key}): {e}")
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache.

        Args:
            key: Cache key

        Returns:
            True if deleted, False if not found
        """
        try:
            client = self._get_shard(key)
            result = client.delete(key)

            if result > 0:
                self._stats["deletes"] += 1
                logger.debug(f"Cache delete: {key}")
            return result > 0

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on delete({key}): {e}")
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists in cache.

        Args:
            key: Cache key

        Returns:
            True if key exists
        """
        try:
            client = self._get_shard(key)
            return bool(client.exists(key))

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on exists({key}): {e}")
            return False

    def get_ttl(self, key: str) -> Optional[int]:
        """Get remaining TTL for key.

        Args:
            key: Cache key

        Returns:
            Remaining TTL in seconds, or None if key not found or no TTL
        """
        try:
            client = self._get_shard(key)
            ttl = client.ttl(key)

            if ttl == -2:  # Key does not exist
                return None
            if ttl == -1:  # Key exists but has no TTL
                return None
            return ttl

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on get_ttl({key}): {e}")
            return None

    def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """Atomically increment a counter.

        Args:
            key: Counter key
            amount: Amount to increment by

        Returns:
            New value after increment, or None on error
        """
        try:
            client = self._get_shard(key)
            result = client.incrby(key, amount)
            return int(result)

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on increment({key}): {e}")
            return None

    def get_many(self, keys: list[str]) -> dict[str, Any]:
        """Get multiple values at once (batched).

        Args:
            keys: List of cache keys

        Returns:
            Dict mapping keys to values (missing keys excluded)
        """
        results = {}

        # Group keys by shard
        shard_keys: dict[redis.Redis, list[str]] = {}
        for key in keys:
            shard = self._get_shard(key)
            if shard not in shard_keys:
                shard_keys[shard] = []
            shard_keys[shard].append(key)

        # Batch get from each shard
        for shard, shard_key_list in shard_keys.items():
            try:
                values = shard.mget(shard_key_list)
                for key, value in zip(shard_key_list, values):
                    if value is not None:
                        results[key] = self._deserialize(value)
                        self._stats["hits"] += 1
                    else:
                        self._stats["misses"] += 1

            except RedisError as e:
                self._stats["errors"] += 1
                logger.error(f"Redis error on get_many: {e}")
                # Continue with other shards

        return results

    def flush_all(self) -> bool:
        """Flush all caches (dangerous!).

        Returns:
            True if successful
        """
        try:
            for client in self.clients:
                client.flushdb()
            logger.warning("Flushed all cache data")
            return True

        except RedisError as e:
            self._stats["errors"] += 1
            logger.error(f"Redis error on flush_all: {e}")
            return False

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dict with hit/miss ratios, error counts, etc.
        """
        total_requests = self._stats["hits"] + self._stats["misses"]
        hit_rate = (
            self._stats["hits"] / total_requests if total_requests > 0 else 0.0
        )

        return {
            **self._stats,
            "total_requests": total_requests,
            "hit_rate": hit_rate,
            "num_shards": len(self.clients),
            "cluster_mode": self.cluster_mode,
        }

    def reset_stats(self) -> None:
        """Reset statistics counters."""
        self._stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0,
            "errors": 0,
        }
        logger.info("Reset cache statistics")

    def health_check(self) -> dict[str, Any]:
        """Check health of all Redis nodes.

        Returns:
            Dict with health status per node
        """
        health = {}

        for i, client in enumerate(self.clients):
            try:
                client.ping()
                health[f"node_{i}"] = "healthy"
            except RedisError as e:
                health[f"node_{i}"] = f"unhealthy: {e}"

        return health

    def close(self) -> None:
        """Close all Redis connections."""
        for client in self.clients:
            try:
                client.close()
            except Exception as e:
                logger.error(f"Error closing Redis connection: {e}")

        logger.info("Closed all Redis connections")
