"""
Tests for L0, L1, and L2 generators.

Covers:
- L0 DeterministicGenerator (pattern matching, regex, FAQ)
- L1 TemplateGenerator (Jinja2 templates, slot filling)
- L2 LLMGenerator (mocked model for speed)
- Latency benchmarks for all levels
"""

import pytest

from silence.core.generators import (
    L0DeterministicGenerator,
    L1TemplateGenerator,
    L2LLMGenerator,
)


# ===== L0 DeterministicGenerator Tests =====


class TestL0DeterministicGenerator:
    """Tests for L0 deterministic pattern matching."""

    @pytest.fixture
    def l0_generator(self):
        """Create L0 generator instance."""
        return L0DeterministicGenerator()

    def test_exact_match(self, l0_generator):
        """Test exact pattern matching."""
        result = l0_generator.generate("hello")
        assert result.confidence > 0.9
        assert "Hello" in result.output
        assert result.latency_ms < 10  # Should be very fast
        assert result.metadata["match_type"] == "exact"

    def test_exact_match_case_insensitive(self, l0_generator):
        """Test case-insensitive matching."""
        result = l0_generator.generate("HELLO")
        assert result.confidence > 0.9
        assert result.output != ""

    def test_faq_match(self, l0_generator):
        """Test FAQ lookup."""
        result = l0_generator.generate("what is python")
        assert result.confidence > 0.9
        assert "Python" in result.output
        assert "programming language" in result.output.lower()
        assert result.metadata["match_type"] == "faq"

    def test_regex_pattern_list_to_set(self, l0_generator):
        """Test regex pattern for list to set conversion."""
        queries = [
            "convert list to set",
            "how to convert a list to a set in python",
            "convert a list to set",
        ]
        for query in queries:
            result = l0_generator.generate(query)
            assert result.confidence > 0.85
            assert "set(my_list)" in result.output
            assert result.metadata["match_type"] == "regex"

    def test_regex_pattern_dict_to_list(self, l0_generator):
        """Test regex pattern for dict to list conversion."""
        result = l0_generator.generate("convert dict to list")
        assert result.confidence > 0.85
        assert "list(my_dict" in result.output

    def test_no_match(self, l0_generator):
        """Test query with no matching pattern."""
        result = l0_generator.generate(
            "This is a very complex query that doesn't match any pattern"
        )
        assert result.confidence == 0.0
        assert result.output == ""
        assert result.metadata["match_type"] == "none"

    def test_add_pattern_exact(self, l0_generator):
        """Test adding exact match pattern."""
        l0_generator.add_pattern("test query", "test response", "exact")
        result = l0_generator.generate("test query")
        assert result.confidence > 0.9
        assert result.output == "test response"

    def test_add_pattern_faq(self, l0_generator):
        """Test adding FAQ entry."""
        l0_generator.add_pattern(
            "what is testing", "Testing is important", "faq"
        )
        result = l0_generator.generate("what is testing")
        assert result.confidence > 0.9
        assert "Testing is important" in result.output

    def test_remove_pattern(self, l0_generator):
        """Test removing a pattern."""
        # Remove existing pattern
        removed = l0_generator.remove_pattern("hello", "exact")
        assert removed is True

        # Query should now return no match
        result = l0_generator.generate("hello")
        assert result.confidence == 0.0

    def test_get_stats(self, l0_generator):
        """Test statistics retrieval."""
        stats = l0_generator.get_stats()
        assert "exact_patterns" in stats
        assert "regex_patterns" in stats
        assert "faq_entries" in stats
        assert stats["total_patterns"] > 0

    def test_is_available(self, l0_generator):
        """Test availability check."""
        assert l0_generator.is_available() is True


# ===== L1 TemplateGenerator Tests =====


class TestL1TemplateGenerator:
    """Tests for L1 template-based generation."""

    @pytest.fixture
    def l1_generator(self):
        """Create L1 generator instance."""
        return L1TemplateGenerator()

    def test_code_explanation_template(self, l1_generator):
        """Test code explanation template."""
        context = {
            "template_key": "code_explanation",
            "slots": {
                "action": "sort a list",
                "language": "python",
                "code_example": "sorted_list = sorted(my_list)",
                "notes": ["This creates a new list", "Original list is unchanged"],
                "complexity": "basic",
            },
        }
        result = l1_generator.generate("how to sort", context)
        assert result.confidence > 0.6
        assert "sort a list" in result.output
        assert "python" in result.output.lower()
        assert "sorted_list" in result.output
        assert result.latency_ms < 100

    def test_function_signature_template(self, l1_generator):
        """Test function signature template."""
        context = {
            "template_key": "function_signature",
            "slots": {
                "function_name": "calculate_sum",
                "language": "python",
                "signature": "def calculate_sum(a: int, b: int) -> int:",
                "parameters": [
                    {"name": "a", "type": "int", "description": "First number"},
                    {"name": "b", "type": "int", "description": "Second number"},
                ],
                "return_type": "int",
                "example": "result = calculate_sum(5, 3)  # Returns 8",
            },
        }
        result = l1_generator.generate("show me the signature", context)
        assert result.confidence > 0.6
        assert "calculate_sum" in result.output
        assert "Parameters:" in result.output

    def test_no_context(self, l1_generator):
        """Test generation without context."""
        result = l1_generator.generate("some query")
        assert result.confidence == 0.0
        assert result.output == ""

    def test_invalid_template_key(self, l1_generator):
        """Test with invalid template key."""
        context = {"template_key": "nonexistent_template"}
        result = l1_generator.generate("query", context)
        assert result.confidence == 0.0

    def test_missing_required_slots(self, l1_generator):
        """Test with missing required slots."""
        context = {
            "template_key": "code_explanation",
            "slots": {
                "action": "test",
                # Missing other required slots
            },
        }
        result = l1_generator.generate("query", context)
        # Should still work but with lower confidence
        assert result.confidence >= 0.0

    def test_invalid_slot_type(self, l1_generator):
        """Test with invalid slot types."""
        context = {
            "template_key": "code_explanation",
            "slots": {
                "action": "test",
                "language": "python",
                "code_example": "test",
                "notes": "should be a list",  # Wrong type
                "complexity": "basic",
            },
        }
        result = l1_generator.generate("query", context)
        assert result.confidence < 0.5  # Low confidence due to validation errors

    def test_add_template(self, l1_generator):
        """Test adding a custom template."""
        template = "Hello {{ name }}! You are {{ age }} years old."
        schema = {"name": str, "age": str}

        l1_generator.add_template("greeting", template, schema)

        context = {
            "template_key": "greeting",
            "slots": {"name": "Alice", "age": "30"},
        }
        result = l1_generator.generate("greet", context)
        assert result.confidence > 0.6
        assert "Alice" in result.output
        assert "30" in result.output

    def test_remove_template(self, l1_generator):
        """Test removing a template."""
        removed = l1_generator.remove_template("code_explanation")
        assert removed is True

        # Template should no longer be available
        context = {"template_key": "code_explanation", "slots": {}}
        result = l1_generator.generate("query", context)
        assert result.confidence == 0.0

    def test_get_template_keys(self, l1_generator):
        """Test retrieving template keys."""
        keys = l1_generator.get_template_keys()
        assert isinstance(keys, list)
        assert "code_explanation" in keys
        assert "function_signature" in keys

    def test_get_stats(self, l1_generator):
        """Test statistics retrieval."""
        stats = l1_generator.get_stats()
        assert "total_templates" in stats
        assert "template_keys" in stats
        assert stats["total_templates"] > 0

    def test_is_available(self, l1_generator):
        """Test availability check."""
        assert l1_generator.is_available() is True


# ===== L2 LLMGenerator Tests (Mocked) =====


class TestL2LLMGenerator:
    """Tests for L2 LLM-based generation."""

    @pytest.fixture
    def l2_generator_mock(self, monkeypatch):
        """Create L2 generator with mocked model loading."""
        import torch

        # Mock the model loading to avoid downloading
        def mock_from_pretrained(*args, **kwargs):
            """Mock model class."""

            class MockModel:
                def eval(self):
                    return self

                def to(self, device):
                    return self

                def generate(self, input_ids=None, **kwargs):
                    # Return mock tensor (input + generated tokens)
                    return torch.tensor([[1, 2, 3, 4, 5, 6, 7, 8]])

                def parameters(self):
                    return [torch.zeros(100)]

            return MockModel()

        def mock_tokenizer(*args, **kwargs):
            """Mock tokenizer class."""

            class MockTokenizerOutput:
                def __init__(self):
                    self.input_ids = torch.tensor([[1, 2, 3]])

                def to(self, device):
                    return self

                def __getitem__(self, key):
                    return getattr(self, key)

            class MockTokenizer:
                eos_token_id = 0

                def __call__(self, text, return_tensors=None):
                    return MockTokenizerOutput()

                def apply_chat_template(self, messages, **kwargs):
                    return "mocked prompt"

                def decode(self, tokens, **kwargs):
                    return "This is a mocked LLM response."

            return MockTokenizer()

        monkeypatch.setattr(
            "silence.core.generators.l2_llm.AutoModelForCausalLM.from_pretrained",
            mock_from_pretrained,
        )
        monkeypatch.setattr(
            "silence.core.generators.l2_llm.AutoTokenizer.from_pretrained",
            mock_tokenizer,
        )

        return L2LLMGenerator(model_name="mock-model", device="cpu", quantize=False)

    def test_generate_basic(self, l2_generator_mock):
        """Test basic generation."""
        result = l2_generator_mock.generate("What is Python?")
        assert result.confidence > 0.6
        assert len(result.output) > 0
        assert result.metadata["level"] == "L2"

    def test_generate_with_context(self, l2_generator_mock):
        """Test generation with context."""
        context = {
            "system_prompt": "You are a coding expert.",
            "history": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there!"},
            ],
        }
        result = l2_generator_mock.generate("Tell me about Python", context)
        assert result.confidence > 0.6
        assert len(result.output) > 0

    def test_is_available(self, l2_generator_mock):
        """Test availability check."""
        assert l2_generator_mock.is_available() is True

    def test_get_stats(self, l2_generator_mock):
        """Test statistics retrieval."""
        stats = l2_generator_mock.get_stats()
        assert "model_name" in stats
        assert "device" in stats
        assert "available" in stats
        assert stats["available"] is True


# ===== Benchmark Tests =====


@pytest.mark.benchmark(group="l0")
def test_l0_latency_exact_match(benchmark):
    """Benchmark L0 exact match latency."""
    generator = L0DeterministicGenerator()
    result = benchmark(generator.generate, "hello")
    assert result.latency_ms < 1.0  # Target: <1ms


@pytest.mark.benchmark(group="l0")
def test_l0_latency_regex(benchmark):
    """Benchmark L0 regex match latency."""
    generator = L0DeterministicGenerator()
    result = benchmark(generator.generate, "convert list to set")
    assert result.latency_ms < 1.0  # Target: <1ms


@pytest.mark.benchmark(group="l1")
def test_l1_latency_template(benchmark):
    """Benchmark L1 template rendering latency."""
    generator = L1TemplateGenerator()
    context = {
        "template_key": "code_explanation",
        "slots": {
            "action": "test",
            "language": "python",
            "code_example": "test()",
            "notes": [],
            "complexity": "basic",
        },
    }
    result = benchmark(generator.generate, "query", context)
    assert result.latency_ms < 50.0  # Target: <50ms
