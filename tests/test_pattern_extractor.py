"""Tests for PatternExtractor component."""

import time

import pytest

from silence.learning.loop import GenerationLevel, QueryLog
from silence.learning.pattern_extractor import FrequentPattern, PatternExtractor, QueryPattern


class TestPatternExtractor:
    """Test suite for PatternExtractor."""

    @pytest.fixture
    def extractor(self) -> PatternExtractor:
        """Create PatternExtractor instance."""
        return PatternExtractor(min_cluster_size=3, max_clusters=5)

    @pytest.fixture
    def sample_logs(self) -> list[QueryLog]:
        """Create sample query logs."""
        current_time = time.time()

        # Create logs with patterns
        logs = []

        # Pattern 1: Python questions (10 queries)
        for i in range(10):
            logs.append(
                QueryLog(
                    query_id=f"py_{i}",
                    query=f"How to use Python lists {i}",
                    level_used=GenerationLevel.L1,
                    silence_decision=None,
                    response="Python lists are...",
                    latency_ms=50.0,
                    timestamp=current_time + i,
                    confidence=0.9,
                )
            )

        # Pattern 2: JavaScript questions (8 queries)
        for i in range(8):
            logs.append(
                QueryLog(
                    query_id=f"js_{i}",
                    query=f"JavaScript async await example {i}",
                    level_used=GenerationLevel.L2,
                    silence_decision=None,
                    response="Async/await is...",
                    latency_ms=150.0,
                    timestamp=current_time + 10 + i,
                    confidence=0.8,
                )
            )

        # Pattern 3: Git questions (6 queries)
        for i in range(6):
            logs.append(
                QueryLog(
                    query_id=f"git_{i}",
                    query=f"Git commit message best practices {i}",
                    level_used=GenerationLevel.L1,
                    silence_decision=None,
                    response="Git commit messages should...",
                    latency_ms=60.0,
                    timestamp=current_time + 20 + i,
                    confidence=0.85,
                )
            )

        return logs

    def test_extractor_initialization(self, extractor: PatternExtractor) -> None:
        """Test that extractor initializes correctly."""
        assert extractor.min_cluster_size == 3
        assert extractor.max_clusters == 5

    def test_extract_patterns_insufficient_data(self, extractor: PatternExtractor) -> None:
        """Test that no patterns returned with insufficient data."""
        logs = [
            QueryLog("q1", "test", GenerationLevel.L0, None, "resp", 1.0, time.time(), 0.9),
            QueryLog("q2", "test2", GenerationLevel.L0, None, "resp2", 1.0, time.time(), 0.9),
        ]

        patterns = extractor.extract_patterns(logs)

        assert len(patterns) == 0

    def test_extract_patterns_keyword_based(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test keyword-based pattern extraction."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        # Should find patterns
        assert len(patterns) > 0

        # Check pattern structure
        for pattern in patterns:
            assert isinstance(pattern, QueryPattern)
            assert pattern.query_count >= extractor.min_cluster_size
            assert len(pattern.representative_queries) > 0
            assert len(pattern.keywords) > 0
            assert pattern.avg_confidence > 0.0
            assert pattern.avg_latency_ms > 0.0

    def test_pattern_representative_queries(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test that patterns include representative queries."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        for pattern in patterns:
            assert len(pattern.representative_queries) <= 5
            assert all(isinstance(q, str) for q in pattern.representative_queries)

    def test_pattern_level_distribution(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test that patterns track level distribution."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        for pattern in patterns:
            assert isinstance(pattern.level_distribution, dict)
            assert len(pattern.level_distribution) > 0
            # Check that values are counts
            assert all(isinstance(v, int) and v > 0 for v in pattern.level_distribution.values())

    def test_pattern_metadata(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test that patterns include metadata."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        for pattern in patterns:
            assert "queries" in pattern.metadata
            assert "query_ids" in pattern.metadata
            assert len(pattern.metadata["queries"]) == pattern.query_count

    def test_extract_frequent_patterns(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test frequent pattern extraction."""
        frequent = extractor.extract_frequent_patterns(sample_logs, min_support=0.2)

        # Should find "python" and "javascript" as frequent words
        assert len(frequent) > 0

        for pattern in frequent:
            assert isinstance(pattern, FrequentPattern)
            assert pattern.frequency > 0
            assert 0.0 < pattern.support <= 1.0
            assert len(pattern.example_queries) > 0

    def test_frequent_patterns_min_support(self, extractor: PatternExtractor) -> None:
        """Test that min_support filters patterns correctly."""
        logs = [
            QueryLog(
                f"q{i}",
                f"Python tutorial {i}",
                GenerationLevel.L1,
                None,
                "resp",
                50.0,
                time.time(),
                0.9,
            )
            for i in range(10)
        ]

        # High support (all queries should contain "python")
        frequent = extractor.extract_frequent_patterns(logs, min_support=0.9)

        # "python" should appear
        python_patterns = [p for p in frequent if "python" in p.pattern.lower()]
        assert len(python_patterns) > 0

        # Low support patterns should be filtered out
        frequent_low = extractor.extract_frequent_patterns(logs, min_support=0.01)
        assert len(frequent_low) >= len(frequent)

    def test_frequent_patterns_bigrams(self, extractor: PatternExtractor) -> None:
        """Test that bigrams are extracted."""
        logs = [
            QueryLog(
                f"q{i}",
                "machine learning algorithm",
                GenerationLevel.L2,
                None,
                "resp",
                100.0,
                time.time(),
                0.8,
            )
            for i in range(5)
        ]

        frequent = extractor.extract_frequent_patterns(logs, min_support=0.5)

        # Should find "machine learning" bigram
        bigrams = [p for p in frequent if " " in p.pattern]
        assert len(bigrams) > 0

    def test_keyword_extraction(self, extractor: PatternExtractor) -> None:
        """Test keyword extraction from query."""
        query = "How to use Python lists and dictionaries"

        keywords = extractor._extract_keywords(query)

        # Should filter stopwords
        assert "how" not in keywords
        assert "to" not in keywords
        assert "and" not in keywords

        # Should keep meaningful words
        assert "python" in keywords or "use" in keywords or "lists" in keywords

    def test_keyword_extraction_empty(self, extractor: PatternExtractor) -> None:
        """Test keyword extraction with stopwords only."""
        query = "the a is"

        keywords = extractor._extract_keywords(query)

        # Should return "unknown" for empty keywords
        assert keywords == ["unknown"]

    def test_distillation_training_data(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test distillation training data preparation."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        training_data = extractor.get_distillation_training_data(patterns, sample_logs)

        assert "patterns" in training_data
        assert "total_patterns" in training_data
        assert "total_samples" in training_data

        # Check structure
        assert training_data["total_patterns"] == len(training_data["patterns"])

        for pattern_data in training_data["patterns"]:
            assert "pattern_id" in pattern_data
            assert "keywords" in pattern_data
            assert "query_count" in pattern_data
            assert "samples" in pattern_data

            # Check samples
            for sample in pattern_data["samples"]:
                assert "query" in sample
                assert "response" in sample
                assert "confidence" in sample
                assert "level" in sample

    def test_distillation_data_filters_no_response(self, extractor: PatternExtractor) -> None:
        """Test that training data excludes queries without responses."""
        # Create logs with similar keywords to cluster together
        logs = [
            QueryLog(
                "q1",
                "python tutorial basics",
                GenerationLevel.L1,
                None,
                "response1",
                50.0,
                time.time(),
                0.9,
            ),
            QueryLog(
                "q2",
                "python tutorial guide",
                GenerationLevel.L1,
                None,
                None,
                50.0,
                time.time(),
                0.9,
            ),  # No response
            QueryLog(
                "q3",
                "python tutorial examples",
                GenerationLevel.L1,
                None,
                "response3",
                50.0,
                time.time(),
                0.9,
            ),
            QueryLog(
                "q4",
                "python tutorial help",
                GenerationLevel.L1,
                None,
                "response4",
                50.0,
                time.time(),
                0.9,
            ),
        ]

        patterns = extractor.extract_patterns(logs, use_embeddings=False)
        training_data = extractor.get_distillation_training_data(patterns, logs)

        # Total samples should exclude q2 (no response)
        total_with_responses = sum(1 for p in training_data["patterns"] for s in p["samples"])
        # Should be 3 (q1, q3, q4) - q2 has no response
        assert total_with_responses == 3

    def test_empty_logs(self, extractor: PatternExtractor) -> None:
        """Test with empty logs."""
        patterns = extractor.extract_patterns([])
        assert patterns == []

        frequent = extractor.extract_frequent_patterns([])
        assert frequent == []

    def test_pattern_id_uniqueness(
        self, extractor: PatternExtractor, sample_logs: list[QueryLog]
    ) -> None:
        """Test that pattern IDs are unique."""
        patterns = extractor.extract_patterns(sample_logs, use_embeddings=False)

        pattern_ids = [p.pattern_id for p in patterns]
        assert len(pattern_ids) == len(set(pattern_ids))  # All unique
