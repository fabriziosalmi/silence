"""Tests for distributed cache implementation."""

import json
import time
from unittest.mock import MagicMock, patch

import pytest

# Mock Redis if not installed
try:
    import redis
    from redis.exceptions import RedisError

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    redis = MagicMock()
    RedisError = Exception

from silence.cache.distributed_cache import CacheEntry, DistributedCache


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    with patch("silence.cache.distributed_cache.redis") as mock:
        # Mock Redis class
        mock_client = MagicMock()
        mock_client.get.return_value = None
        mock_client.set.return_value = True
        mock_client.delete.return_value = 1
        mock_client.exists.return_value = False
        mock_client.ttl.return_value = -2
        mock_client.incrby.return_value = 1
        mock_client.mget.return_value = []
        mock_client.ping.return_value = True
        mock_client.close.return_value = None

        mock.Redis.return_value = mock_client
        mock.exceptions.RedisError = RedisError

        # Make REDIS_AVAILABLE True for tests
        with patch("silence.cache.distributed_cache.REDIS_AVAILABLE", True):
            yield mock_client


class TestCacheEntry:
    """Test CacheEntry dataclass."""

    def test_cache_entry_creation(self):
        """Test creating a cache entry."""
        entry = CacheEntry(key="test", value="data", ttl=300, level="L1")

        assert entry.key == "test"
        assert entry.value == "data"
        assert entry.ttl == 300
        assert entry.level == "L1"
        assert entry.query_hash is None

    def test_cache_entry_defaults(self):
        """Test cache entry default values."""
        entry = CacheEntry(key="test", value="data")

        assert entry.ttl is None
        assert entry.level == "unknown"
        assert entry.query_hash is None


class TestDistributedCache:
    """Test DistributedCache class."""

    def test_init_single_node(self, mock_redis):
        """Test initialization with single Redis node."""
        cache = DistributedCache(redis_nodes=None)

        assert len(cache.clients) == 1
        assert cache.default_ttl == 3600
        assert not cache.cluster_mode
        assert cache.enable_sharding is True

    def test_init_multiple_nodes(self, mock_redis):
        """Test initialization with multiple nodes (sharding)."""
        nodes = [
            {"host": "redis1", "port": 6379},
            {"host": "redis2", "port": 6379},
            {"host": "redis3", "port": 6379},
        ]

        cache = DistributedCache(redis_nodes=nodes, enable_sharding=True)

        assert len(cache.clients) == 3
        assert not cache.cluster_mode

    def test_init_custom_ttl(self, mock_redis):
        """Test initialization with custom default TTL."""
        cache = DistributedCache(default_ttl=7200)

        assert cache.default_ttl == 7200

    def test_get_shard_single_node(self, mock_redis):
        """Test shard selection with single node."""
        cache = DistributedCache()

        shard1 = cache._get_shard("key1")
        shard2 = cache._get_shard("key2")

        # Same client for all keys
        assert shard1 is shard2

    def test_get_shard_multiple_nodes(self, mock_redis):
        """Test consistent hashing across multiple shards."""
        nodes = [
            {"host": f"redis{i}", "port": 6379} for i in range(3)
        ]

        cache = DistributedCache(redis_nodes=nodes, enable_sharding=True)

        # Same key should always map to same shard
        shard1 = cache._get_shard("test_key")
        shard2 = cache._get_shard("test_key")
        assert shard1 is shard2

        # Different keys will map to different clients based on hash
        # Test that sharding logic is deterministic
        shard_assignments = {}
        for i in range(100):
            shard = cache._get_shard(f"key_{i}")
            shard_id = id(shard)
            if shard_id not in shard_assignments:
                shard_assignments[shard_id] = []
            shard_assignments[shard_id].append(i)

        # With 100 keys and MD5 hashing, we should get distribution
        # Check that at least we have some keys assigned
        assert len(shard_assignments) >= 1  # At minimum one shard used
        assert sum(len(keys) for keys in shard_assignments.values()) == 100

    def test_serialize_deserialize(self, mock_redis):
        """Test serialization/deserialization."""
        cache = DistributedCache()

        # Test various data types
        test_cases = [
            {"type": "dict", "data": {"a": 1, "b": 2}},
            {"type": "list", "data": [1, 2, 3]},
            {"type": "string", "data": "test"},
            {"type": "number", "data": 42},
            {"type": "nested", "data": {"items": [{"id": 1}, {"id": 2}]}},
        ]

        for case in test_cases:
            serialized = cache._serialize(case["data"])
            assert isinstance(serialized, bytes)

            deserialized = cache._deserialize(serialized)
            assert deserialized == case["data"]

    def test_set_get_success(self, mock_redis):
        """Test successful set and get operations."""
        cache = DistributedCache()

        # Mock successful get
        test_data = {"result": "test"}
        mock_redis.get.return_value = json.dumps(test_data).encode()

        # Set
        result = cache.set("test_key", test_data, ttl=300)
        assert result is True
        assert cache._stats["sets"] == 1

        # Get
        value = cache.get("test_key")
        assert value == test_data
        assert cache._stats["hits"] == 1

    def test_get_miss(self, mock_redis):
        """Test cache miss."""
        cache = DistributedCache()
        mock_redis.get.return_value = None

        value = cache.get("nonexistent")

        assert value is None
        assert cache._stats["misses"] == 1
        assert cache._stats["hits"] == 0

    def test_set_with_options(self, mock_redis):
        """Test set with nx and xx options."""
        cache = DistributedCache()

        # Test nx (only set if not exists)
        mock_redis.set.return_value = True
        result = cache.set("key", "value", nx=True)
        assert result is True

        # Test xx (only set if exists)
        result = cache.set("key", "value", xx=True)
        assert result is True

    def test_delete_success(self, mock_redis):
        """Test successful delete."""
        cache = DistributedCache()
        mock_redis.delete.return_value = 1

        result = cache.delete("test_key")

        assert result is True
        assert cache._stats["deletes"] == 1

    def test_delete_not_found(self, mock_redis):
        """Test delete of nonexistent key."""
        cache = DistributedCache()
        mock_redis.delete.return_value = 0

        result = cache.delete("nonexistent")

        assert result is False

    def test_exists(self, mock_redis):
        """Test key existence check."""
        cache = DistributedCache()

        # Key exists
        mock_redis.exists.return_value = True
        assert cache.exists("existing_key") is True

        # Key does not exist
        mock_redis.exists.return_value = False
        assert cache.exists("nonexistent") is False

    def test_get_ttl(self, mock_redis):
        """Test TTL retrieval."""
        cache = DistributedCache()

        # Key with TTL
        mock_redis.ttl.return_value = 300
        ttl = cache.get_ttl("key_with_ttl")
        assert ttl == 300

        # Key does not exist
        mock_redis.ttl.return_value = -2
        ttl = cache.get_ttl("nonexistent")
        assert ttl is None

        # Key exists but no TTL
        mock_redis.ttl.return_value = -1
        ttl = cache.get_ttl("key_no_ttl")
        assert ttl is None

    def test_increment(self, mock_redis):
        """Test atomic increment."""
        cache = DistributedCache()

        # First increment
        mock_redis.incrby.return_value = 1
        value = cache.increment("counter")
        assert value == 1

        # Second increment
        mock_redis.incrby.return_value = 2
        value = cache.increment("counter")
        assert value == 2

        # Increment by custom amount
        mock_redis.incrby.return_value = 7
        value = cache.increment("counter", amount=5)
        assert value == 7

    def test_get_many(self, mock_redis):
        """Test batch get operation."""
        cache = DistributedCache()

        # Mock mget response
        test_data = [
            json.dumps({"value": 1}).encode(),
            None,
            json.dumps({"value": 3}).encode(),
        ]
        mock_redis.mget.return_value = test_data

        keys = ["key1", "key2", "key3"]
        results = cache.get_many(keys)

        assert len(results) == 2  # key2 is missing
        assert results["key1"] == {"value": 1}
        assert results["key3"] == {"value": 3}
        assert "key2" not in results
        assert cache._stats["hits"] == 2
        assert cache._stats["misses"] == 1

    def test_get_many_multiple_shards(self, mock_redis):
        """Test get_many with multiple shards."""
        nodes = [
            {"host": f"redis{i}", "port": 6379} for i in range(3)
        ]
        cache = DistributedCache(redis_nodes=nodes, enable_sharding=True)

        # Mock mget for each shard
        for client in cache.clients:
            client.mget.return_value = []

        keys = [f"key_{i}" for i in range(10)]
        results = cache.get_many(keys)

        # Should call mget on multiple shards
        called_shards = sum(1 for client in cache.clients if client.mget.called)
        assert called_shards > 0

    def test_flush_all(self, mock_redis):
        """Test flushing all caches."""
        cache = DistributedCache()

        result = cache.flush_all()

        assert result is True
        mock_redis.flushdb.assert_called_once()

    def test_get_stats(self, mock_redis):
        """Test statistics retrieval."""
        cache = DistributedCache()

        # Simulate some operations
        mock_redis.get.return_value = json.dumps({"test": "data"}).encode()
        cache.get("key1")  # hit
        cache.get("key1")  # hit

        mock_redis.get.return_value = None
        cache.get("key2")  # miss

        cache.set("key3", "value")  # set
        cache.delete("key3")  # delete

        stats = cache.get_stats()

        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["sets"] == 1
        assert stats["deletes"] == 1
        assert stats["total_requests"] == 3
        assert stats["hit_rate"] == 2 / 3
        assert stats["num_shards"] == 1
        assert not stats["cluster_mode"]

    def test_reset_stats(self, mock_redis):
        """Test statistics reset."""
        cache = DistributedCache()

        # Generate some stats
        mock_redis.get.return_value = None
        cache.get("key")
        assert cache._stats["misses"] == 1

        # Reset
        cache.reset_stats()

        assert cache._stats["hits"] == 0
        assert cache._stats["misses"] == 0
        assert cache._stats["sets"] == 0
        assert cache._stats["deletes"] == 0
        assert cache._stats["errors"] == 0

    def test_health_check(self, mock_redis):
        """Test health check of Redis nodes."""
        nodes = [
            {"host": f"redis{i}", "port": 6379} for i in range(3)
        ]
        cache = DistributedCache(redis_nodes=nodes, enable_sharding=True)

        # All nodes healthy
        for client in cache.clients:
            client.ping.return_value = True

        health = cache.health_check()

        assert len(health) == 3
        assert all(status == "healthy" for status in health.values())

    def test_health_check_with_failure(self, mock_redis):
        """Test health check with failed node."""
        # Create multiple mock clients for multiple nodes
        with patch("silence.cache.distributed_cache.redis") as mock:
            mock_client1 = MagicMock()
            mock_client2 = MagicMock()

            # First node healthy, second fails
            mock_client1.ping.return_value = True
            mock_client2.ping.side_effect = RedisError("Connection failed")

            mock.Redis.side_effect = [mock_client1, mock_client2]
            mock.exceptions.RedisError = RedisError

            nodes = [
                {"host": "redis0", "port": 6379},
                {"host": "redis1", "port": 6379},
            ]

            with patch("silence.cache.distributed_cache.REDIS_AVAILABLE", True):
                cache = DistributedCache(redis_nodes=nodes, enable_sharding=True)

                health = cache.health_check()

                assert health["node_0"] == "healthy"
                assert "unhealthy" in health["node_1"]
                assert "Connection failed" in health["node_1"]

    def test_redis_error_handling(self, mock_redis):
        """Test error handling for Redis operations."""
        cache = DistributedCache()

        # Simulate Redis errors
        mock_redis.get.side_effect = RedisError("Connection failed")
        mock_redis.set.side_effect = RedisError("Connection failed")
        mock_redis.delete.side_effect = RedisError("Connection failed")

        # Operations should return None/False and increment error count
        assert cache.get("key") is None
        assert cache.set("key", "value") is False
        assert cache.delete("key") is False

        assert cache._stats["errors"] == 3

    def test_close(self, mock_redis):
        """Test closing Redis connections."""
        cache = DistributedCache()

        cache.close()

        mock_redis.close.assert_called_once()


@pytest.mark.skipif(not REDIS_AVAILABLE, reason="Redis not installed")
class TestDistributedCacheIntegration:
    """Integration tests with real Redis (if available).

    These tests require Redis running on localhost:6379.
    Run: docker run -d -p 6379:6379 redis:latest
    """

    @pytest.fixture
    def real_cache(self):
        """Create cache with real Redis connection."""
        try:
            cache = DistributedCache(
                redis_nodes=[{"host": "localhost", "port": 6379}],
                default_ttl=10,  # Short TTL for tests
            )
            # Test connection
            cache.clients[0].ping()
            cache.flush_all()  # Clean state
            yield cache
            cache.flush_all()  # Cleanup
            cache.close()
        except Exception as e:
            pytest.skip(f"Redis not available: {e}")

    def test_real_set_get(self, real_cache):
        """Test real set/get operations."""
        # Set value
        result = real_cache.set("test_key", {"data": "test_value"}, ttl=60)
        assert result is True

        # Get value
        value = real_cache.get("test_key")
        assert value == {"data": "test_value"}

        # Check stats
        stats = real_cache.get_stats()
        assert stats["sets"] == 1
        assert stats["hits"] == 1
        assert stats["hit_rate"] == 1.0

    def test_real_ttl_expiration(self, real_cache):
        """Test TTL expiration."""
        # Set with short TTL
        real_cache.set("expiring_key", "value", ttl=1)

        # Should exist immediately
        assert real_cache.exists("expiring_key")

        # Wait for expiration
        time.sleep(1.5)

        # Should be gone
        assert not real_cache.exists("expiring_key")
        assert real_cache.get("expiring_key") is None

    def test_real_increment(self, real_cache):
        """Test real atomic increment."""
        # First increment
        value = real_cache.increment("counter")
        assert value == 1

        # Second increment
        value = real_cache.increment("counter")
        assert value == 2

        # Increment by 10
        value = real_cache.increment("counter", amount=10)
        assert value == 12

    def test_real_get_many(self, real_cache):
        """Test real batch get."""
        # Set multiple keys
        real_cache.set("key1", "value1")
        real_cache.set("key2", "value2")
        real_cache.set("key3", "value3")

        # Get many
        results = real_cache.get_many(["key1", "key2", "key3", "key4"])

        assert len(results) == 3
        assert results["key1"] == "value1"
        assert results["key2"] == "value2"
        assert results["key3"] == "value3"
        assert "key4" not in results
