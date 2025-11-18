"""
L0 Deterministic Generator - Ultra-fast pattern matching and template responses.

This generator handles simple, deterministic queries using:
- Exact pattern matching with regex
- Template-based responses
- FAQ dictionary lookup
- No ML inference required

Target latency: <1ms P95
"""

import re
import time
from typing import Any

from .base import Generator, GenerationResult


class L0DeterministicGenerator(Generator):
    """
    Level 0 generator using deterministic pattern matching.

    Handles simple queries with pre-defined patterns and templates.
    Ultra-fast response times (<1ms) for common, predictable queries.
    """

    def __init__(self) -> None:
        """Initialize the L0 generator with patterns and templates."""
        self._available = True

        # Exact match patterns (case-insensitive)
        self._exact_patterns: dict[str, str] = {
            "hello": "Hello! How can I help you today?",
            "hi": "Hi there! What can I do for you?",
            "help": "I can help you with programming questions, code examples, and technical guidance.",
            "thanks": "You're welcome! Let me know if you need anything else.",
            "thank you": "You're welcome! Happy to help!",
        }

        # Regex patterns with templates
        self._regex_patterns: list[tuple[re.Pattern[str], str]] = [
            # List conversion patterns (common Python question) - SPECIFIC PATTERNS FIRST
            (
                re.compile(
                    r"^(?:how\s+)?(?:to\s+)?convert\s+(?:a\s+)?list\s+to\s+(?:a\s+)?set(?:\s+in\s+python)?\??$",
                    re.IGNORECASE,
                ),
                "To convert a list to a set in Python: `my_set = set(my_list)`. This removes duplicates and creates an unordered collection.",
            ),
            # Dictionary to list
            (
                re.compile(
                    r"^(?:how\s+)?(?:to\s+)?convert\s+(?:a\s+)?dict(?:ionary)?\s+to\s+(?:a\s+)?list(?:\s+in\s+python)?\??$",
                    re.IGNORECASE,
                ),
                "To convert dict to list in Python: `list(my_dict.keys())` for keys, `list(my_dict.values())` for values, or `list(my_dict.items())` for key-value pairs.",
            ),
            # String to int
            (
                re.compile(
                    r"^(?:how\s+)?(?:to\s+)?convert\s+(?:a\s+)?string\s+to\s+(?:an?\s+)?int(?:eger)?(?:\s+in\s+python)?\??$",
                    re.IGNORECASE,
                ),
                "To convert string to int in Python: `int('123')`. Add error handling with try/except for ValueError if the string isn't a valid number.",
            ),
            # Simple greetings
            (
                re.compile(r"^(good\s+)?(morning|afternoon|evening)$", re.IGNORECASE),
                "Good {match}! How can I assist you?",
            ),
            # What is X?
            (
                re.compile(r"^what\s+is\s+(\w+)\??$", re.IGNORECASE),
                "Let me explain {match}: I'd need more context to provide a detailed answer.",
            ),
            # How to X? - GENERIC PATTERN LAST
            (
                re.compile(r"^how\s+to\s+(.+?)\??$", re.IGNORECASE),
                "To {match}, you'll need specific steps. Let me route this to a more capable model.",
            ),
        ]

        # FAQ knowledge base
        self._faq: dict[str, str] = {
            "what is python": "Python is a high-level, interpreted programming language known for its simplicity and readability. Created by Guido van Rossum in 1991.",
            "what is git": "Git is a distributed version control system for tracking changes in source code during software development.",
            "what is docker": "Docker is a platform for developing, shipping, and running applications in containers - isolated environments that package code and dependencies.",
            "what is kubernetes": "Kubernetes (K8s) is an open-source container orchestration platform for automating deployment, scaling, and management of containerized applications.",
            "what is api": "API (Application Programming Interface) is a set of rules and protocols that allows different software applications to communicate with each other.",
            "what is rest": "REST (Representational State Transfer) is an architectural style for designing networked applications using HTTP requests to access and manipulate data.",
        }

    def generate(
        self, query: str, context: dict[str, Any] | None = None
    ) -> GenerationResult:
        """
        Generate a response using deterministic pattern matching.

        Args:
            query: Input query string
            context: Optional context (unused in L0)

        Returns:
            GenerationResult with matched response and high confidence
        """
        start_time = time.perf_counter()

        # Normalize query
        normalized = query.strip().lower()

        # Try exact match first (fastest)
        if normalized in self._exact_patterns:
            output = self._exact_patterns[normalized]
            latency_ms = (time.perf_counter() - start_time) * 1000
            return GenerationResult(
                output=output,
                confidence=0.95,
                latency_ms=latency_ms,
                metadata={
                    "level": "L0",
                    "match_type": "exact",
                    "pattern": normalized,
                },
            )

        # Try FAQ lookup
        if normalized in self._faq:
            output = self._faq[normalized]
            latency_ms = (time.perf_counter() - start_time) * 1000
            return GenerationResult(
                output=output,
                confidence=0.95,
                latency_ms=latency_ms,
                metadata={
                    "level": "L0",
                    "match_type": "faq",
                    "question": normalized,
                },
            )

        # Try regex patterns
        for pattern, template in self._regex_patterns:
            match = pattern.match(query.strip())
            if match:
                # Extract matched groups for template
                groups = match.groups()
                if groups:
                    # Use first non-None group
                    matched_text = next((g for g in groups if g is not None), "")
                    output = template.format(match=matched_text)
                else:
                    output = template.format(match="")

                latency_ms = (time.perf_counter() - start_time) * 1000
                return GenerationResult(
                    output=output,
                    confidence=0.90,
                    latency_ms=latency_ms,
                    metadata={
                        "level": "L0",
                        "match_type": "regex",
                        "pattern": pattern.pattern,
                    },
                )

        # No match found - return low confidence
        latency_ms = (time.perf_counter() - start_time) * 1000
        return GenerationResult(
            output="",
            confidence=0.0,
            latency_ms=latency_ms,
            metadata={
                "level": "L0",
                "match_type": "none",
                "reason": "no_pattern_match",
            },
        )

    def is_available(self) -> bool:
        """Check if L0 generator is available (always true)."""
        return self._available

    def add_pattern(self, pattern: str, response: str, pattern_type: str = "exact") -> None:
        """
        Add a new pattern to the generator.

        Args:
            pattern: Pattern string (exact match or regex)
            response: Response template
            pattern_type: Type of pattern ('exact', 'regex', 'faq')
        """
        if pattern_type == "exact":
            self._exact_patterns[pattern.lower()] = response
        elif pattern_type == "faq":
            self._faq[pattern.lower()] = response
        elif pattern_type == "regex":
            compiled = re.compile(pattern, re.IGNORECASE)
            self._regex_patterns.append((compiled, response))
        else:
            raise ValueError(f"Unknown pattern type: {pattern_type}")

    def remove_pattern(self, pattern: str, pattern_type: str = "exact") -> bool:
        """
        Remove a pattern from the generator.

        Args:
            pattern: Pattern to remove
            pattern_type: Type of pattern ('exact', 'regex', 'faq')

        Returns:
            True if pattern was removed, False if not found
        """
        normalized = pattern.lower()

        if pattern_type == "exact":
            if normalized in self._exact_patterns:
                del self._exact_patterns[normalized]
                return True
        elif pattern_type == "faq":
            if normalized in self._faq:
                del self._faq[normalized]
                return True
        elif pattern_type == "regex":
            # Remove by pattern string match
            original_len = len(self._regex_patterns)
            self._regex_patterns = [
                (p, r) for p, r in self._regex_patterns if p.pattern != pattern
            ]
            return len(self._regex_patterns) < original_len

        return False

    def get_stats(self) -> dict[str, Any]:
        """Get statistics about loaded patterns."""
        return {
            "exact_patterns": len(self._exact_patterns),
            "regex_patterns": len(self._regex_patterns),
            "faq_entries": len(self._faq),
            "total_patterns": len(self._exact_patterns)
            + len(self._regex_patterns)
            + len(self._faq),
        }
