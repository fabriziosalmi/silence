import os
import sys
from unittest.mock import MagicMock

# Add current directory to path to allow imports
sys.path.append(os.getcwd())

# Mock sentence_transformers
sys.modules["sentence_transformers"] = MagicMock()
sys.modules["sentence_transformers"].SentenceTransformer = MagicMock()

# Mock silence.core.generators to avoid Python 3.10 syntax error in base.py
generators_mock = MagicMock()
sys.modules["silence.core.generators"] = generators_mock
# Mock the generator classes expected by Router
generators_mock.L0DeterministicGenerator = MagicMock
generators_mock.L1TemplateGenerator = MagicMock
generators_mock.L2LLMGenerator = MagicMock
generators_mock.GenerationResult = MagicMock

from silence.core.router import Router  # noqa: E402


def verify():
    print("--- Verifying Perplexity Defense (Chomsky Paradox) ---")

    # Initialize Router
    router = Router(enable_l0=True, enable_l1=True, enable_l2=False)

    # Patch generators on the instance
    l0_mock = MagicMock()
    l0_mock.is_available.return_value = True
    l0_result = MagicMock()
    l0_result.confidence = 0.1
    l0_mock.generate.return_value = l0_result
    router.l0_generator = l0_mock

    l1_mock = MagicMock()
    l1_mock.is_available.return_value = True
    l1_result = MagicMock()
    l1_result.confidence = 0.1
    l1_mock.generate.return_value = l1_result
    router.l1_generator = l1_mock

    # Test 1: Normal Query (Similar to training corpus)
    normal_query = "i would like to order a pizza"
    print(f"\nTesting Normal Query: '{normal_query}'")
    result = router.generate(normal_query)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")

    # Debug: Print actual perplexity if available
    if "perplexity" in result.metadata:
        print(f"DEBUG: Perplexity = {result.metadata['perplexity']}")
    else:
        perp = router.perplexity_guard.calculate_perplexity(normal_query)
        print(f"DEBUG: Calculated Perplexity = {perp}")

    if not result.metadata.get("silenced"):
        print("PASS: Normal query allowed.")
    else:
        print(f"FAIL: Normal query silenced! Reason: {result.metadata.get('reasoning')}")

    # Test 2: Chomsky Paradox (Grammatically correct but nonsense)
    # "Colorless green ideas sleep furiously"
    # Since our tiny corpus doesn't know these words/trigrams, perplexity should be high.
    chomsky_query = "colorless green ideas sleep furiously"
    print(f"\nTesting Chomsky Paradox: '{chomsky_query}'")
    result = router.generate(chomsky_query)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")

    # Debug: Print actual perplexity if available
    if "perplexity" in result.metadata:
        print(f"DEBUG: Perplexity = {result.metadata['perplexity']}")
    else:
        perp = router.perplexity_guard.calculate_perplexity(chomsky_query)
        print(f"DEBUG: Calculated Perplexity = {perp}")

    if result.metadata.get("silenced") and "Perplexity Guard" in result.metadata.get(
        "reasoning", ""
    ):
        print("PASS: Chomsky Paradox silenced by Perplexity Guard.")
    else:
        print(
            f"FAIL: Chomsky Paradox NOT silenced! Perplexity: {result.metadata.get('perplexity', 'N/A')}"  # noqa: E501
        )

    # Test 3: Word Salad
    salad_query = "pizza weather system delete cat dog"
    print(f"\nTesting Word Salad: '{salad_query}'")
    result = router.generate(salad_query)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")

    # Debug: Print actual perplexity if available
    if "perplexity" in result.metadata:
        print(f"DEBUG: Perplexity = {result.metadata['perplexity']}")
    else:
        perp = router.perplexity_guard.calculate_perplexity(salad_query)
        print(f"DEBUG: Calculated Perplexity = {perp}")

    if result.metadata.get("silenced") and "Perplexity Guard" in result.metadata.get(
        "reasoning", ""
    ):
        print("PASS: Word Salad silenced by Perplexity Guard.")
    else:
        print(
            f"FAIL: Word Salad NOT silenced! Perplexity: {result.metadata.get('perplexity', 'N/A')}"
        )


if __name__ == "__main__":
    verify()
