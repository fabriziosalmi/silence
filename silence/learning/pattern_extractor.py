"""
Pattern Extractor - discovers query patterns for distillation.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np

from silence.learning.loop import GenerationLevel, QueryLog


@dataclass
class QueryPattern:
    """Discovered query pattern."""

    pattern_id: str
    cluster_id: int
    representative_queries: list[str]
    query_count: int
    avg_confidence: float
    avg_latency_ms: float
    level_distribution: dict[str, int]
    keywords: list[str]
    metadata: dict[str, Any]


@dataclass
class FrequentPattern:
    """Frequent word/phrase pattern."""

    pattern: str
    frequency: int
    support: float  # Percentage of queries containing this pattern
    example_queries: list[str]


class PatternExtractor:
    """
    Extracts patterns from query logs for distillation.

    Uses:
    - K-means clustering on query embeddings
    - Frequent pattern mining (word n-grams)
    - Keyword extraction (TF-IDF-like)
    """

    def __init__(self, min_cluster_size: int = 10, max_clusters: int = 20):
        """Initialize PatternExtractor.

        Args:
            min_cluster_size: Minimum queries per cluster
            max_clusters: Maximum number of clusters to create
        """
        self.min_cluster_size = min_cluster_size
        self.max_clusters = max_clusters

    def extract_patterns(
        self, query_logs: list[QueryLog], use_embeddings: bool = False
    ) -> list[QueryPattern]:
        """Extract query patterns from logs.

        Args:
            query_logs: List of query logs to analyze
            use_embeddings: Whether to use embeddings (requires sentence-transformers)

        Returns:
            List of discovered patterns
        """
        if len(query_logs) < self.min_cluster_size:
            return []

        if use_embeddings:
            return self._extract_with_embeddings(query_logs)
        else:
            return self._extract_with_keywords(query_logs)

    def _extract_with_keywords(self, query_logs: list[QueryLog]) -> list[QueryPattern]:
        """Extract patterns using keyword-based clustering."""
        # Simple keyword-based clustering
        clusters: dict[int, list[QueryLog]] = defaultdict(list)

        # Extract keywords from each query
        for log in query_logs:
            keywords = self._extract_keywords(log.query)
            # Use first keyword as cluster key (simple approach)
            cluster_key = hash(keywords[0] if keywords else "unknown") % self.max_clusters
            clusters[cluster_key].append(log)

        # Convert to QueryPattern objects
        patterns = []
        for cluster_id, logs in clusters.items():
            if len(logs) >= self.min_cluster_size:
                pattern = self._create_pattern_from_cluster(cluster_id, logs)
                patterns.append(pattern)

        return patterns

    def _extract_with_embeddings(self, query_logs: list[QueryLog]) -> list[QueryPattern]:
        """Extract patterns using embedding-based clustering (requires sentence-transformers)."""
        try:
            from sentence_transformers import SentenceTransformer
            from sklearn.cluster import KMeans
        except ImportError:
            # Fallback to keyword-based if libraries not available
            return self._extract_with_keywords(query_logs)

        # Generate embeddings
        model = SentenceTransformer("all-MiniLM-L6-v2")
        queries = [log.query for log in query_logs]
        embeddings = model.encode(queries)

        # Determine optimal cluster count
        n_clusters = min(self.max_clusters, len(query_logs) // self.min_cluster_size)
        if n_clusters < 2:
            return self._extract_with_keywords(query_logs)

        # K-means clustering
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(embeddings)

        # Group by cluster
        clusters: dict[int, list[QueryLog]] = defaultdict(list)
        for log, label in zip(query_logs, cluster_labels):
            clusters[int(label)].append(log)

        # Create patterns
        patterns = []
        for cluster_id, logs in clusters.items():
            if len(logs) >= self.min_cluster_size:
                pattern = self._create_pattern_from_cluster(cluster_id, logs)
                patterns.append(pattern)

        return patterns

    def _create_pattern_from_cluster(
        self, cluster_id: int, logs: list[QueryLog]
    ) -> QueryPattern:
        """Create QueryPattern from cluster of logs."""
        # Extract representative queries (up to 5)
        representative = [log.query for log in logs[:5]]

        # Calculate metrics
        avg_confidence = sum(log.confidence for log in logs) / len(logs)
        avg_latency = sum(log.latency_ms for log in logs) / len(logs)

        # Level distribution
        level_counts: Counter = Counter(log.level_used.value for log in logs)

        # Extract common keywords
        all_keywords = []
        for log in logs:
            all_keywords.extend(self._extract_keywords(log.query))
        keyword_counts = Counter(all_keywords)
        top_keywords = [word for word, _ in keyword_counts.most_common(10)]

        return QueryPattern(
            pattern_id=f"pattern_{cluster_id}",
            cluster_id=cluster_id,
            representative_queries=representative,
            query_count=len(logs),
            avg_confidence=avg_confidence,
            avg_latency_ms=avg_latency,
            level_distribution=dict(level_counts),
            keywords=top_keywords,
            metadata={
                "queries": [log.query for log in logs],
                "query_ids": [log.query_id for log in logs],
            },
        )

    def extract_frequent_patterns(
        self, query_logs: list[QueryLog], min_support: float = 0.1
    ) -> list[FrequentPattern]:
        """Extract frequent word patterns (n-grams).

        Args:
            query_logs: List of query logs
            min_support: Minimum frequency (0-1)

        Returns:
            List of frequent patterns
        """
        if not query_logs:
            return []

        total_queries = len(query_logs)
        min_count = int(total_queries * min_support)

        # Extract n-grams (1-grams and 2-grams)
        pattern_examples: dict[str, list[str]] = defaultdict(list)

        for log in query_logs:
            words = log.query.lower().split()

            # 1-grams
            for word in words:
                if len(word) > 2:  # Skip very short words
                    pattern_examples[word].append(log.query)

            # 2-grams
            for i in range(len(words) - 1):
                bigram = f"{words[i]} {words[i+1]}"
                if all(len(w) > 2 for w in [words[i], words[i + 1]]):
                    pattern_examples[bigram].append(log.query)

        # Filter by minimum support
        frequent = []
        for pattern, examples in pattern_examples.items():
            if len(examples) >= min_count:
                # Deduplicate examples
                unique_examples = list(set(examples))[:5]
                frequent.append(
                    FrequentPattern(
                        pattern=pattern,
                        frequency=len(examples),
                        support=len(examples) / total_queries,
                        example_queries=unique_examples,
                    )
                )

        # Sort by frequency
        frequent.sort(key=lambda p: p.frequency, reverse=True)

        return frequent

    def _extract_keywords(self, query: str) -> list[str]:
        """Extract keywords from query (simple approach)."""
        # Simple keyword extraction: lowercase, split, filter stopwords
        stopwords = {
            "the",
            "a",
            "an",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "being",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "may",
            "might",
            "can",
            "to",
            "of",
            "in",
            "for",
            "on",
            "at",
            "by",
            "with",
            "from",
            "as",
            "and",
            "or",
            "but",
            "what",
            "how",
            "when",
            "where",
            "why",
            "which",
            "who",
        }

        words = query.lower().split()
        keywords = [w for w in words if w not in stopwords and len(w) > 2]

        return keywords if keywords else ["unknown"]

    def get_distillation_training_data(
        self, patterns: list[QueryPattern], query_logs: list[QueryLog]
    ) -> dict[str, Any]:
        """Prepare training data for distillation.

        Args:
            patterns: Extracted patterns
            query_logs: Original query logs

        Returns:
            Dictionary with training data structure
        """
        # Create query_id -> log mapping
        log_map = {log.query_id: log for log in query_logs}

        training_data = []

        for pattern in patterns:
            # Get all queries in this pattern
            pattern_queries = []
            for query_id in pattern.metadata.get("query_ids", []):
                if query_id in log_map:
                    log = log_map[query_id]
                    if log.response:  # Only include queries with responses
                        pattern_queries.append(
                            {
                                "query": log.query,
                                "response": log.response,
                                "confidence": log.confidence,
                                "level": log.level_used.value,
                            }
                        )

            if pattern_queries:
                training_data.append(
                    {
                        "pattern_id": pattern.pattern_id,
                        "keywords": pattern.keywords,
                        "query_count": len(pattern_queries),
                        "samples": pattern_queries,
                    }
                )

        return {
            "patterns": training_data,
            "total_patterns": len(training_data),
            "total_samples": sum(len(p["samples"]) for p in training_data),
        }
