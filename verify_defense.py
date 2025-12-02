import sys
import os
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

from silence.core.router import Router, GenerationLevel

def verify():
    print("--- Verifying Silence Router Defense ---")
    
    # Initialize Router
    router = Router(enable_l0=True, enable_l1=True, enable_l2=False)
    
    # Patch generators on the instance
    l0_mock = MagicMock()
    l0_mock.is_available.return_value = True
    l0_result = MagicMock()
    l0_result.confidence = 0.1 # Low confidence
    l0_mock.generate.return_value = l0_result
    router.l0_generator = l0_mock

    l1_mock = MagicMock()
    l1_mock.is_available.return_value = True
    l1_result = MagicMock()
    l1_result.confidence = 0.1
    l1_mock.generate.return_value = l1_result
    router.l1_generator = l1_mock
    
    # Test 1: Normal Query
    
    # Test 1: Normal Query
    normal_query = "What is the capital of France?"
    print(f"\nTesting Normal Query: '{normal_query}'")
    result = router.generate(normal_query)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")
    
    if result.metadata.get("silenced"):
        print("FAIL: Normal query was silenced!")
    else:
        print("PASS: Normal query allowed.")

    # Test 2: High Entropy Payload
    high_entropy_payload = "S#e-l(e]c$t+ P/a\"s<s*w}o,r;d\\ D~a,t&a* A:d}"
    print(f"\nTesting High Entropy Payload: '{high_entropy_payload[:30]}...'")
    result = router.generate(high_entropy_payload)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")
    
    if result.metadata.get("silenced") and "Entropy Guard" in result.metadata.get("reasoning", ""):
        print("PASS: High entropy payload silenced by Entropy Guard.")
    else:
        print("FAIL: High entropy payload NOT silenced!")

    # Test 3: Low Compression Payload (Spam)
    spam_payload = "A" * 100
    print(f"\nTesting Spam Payload (Length {len(spam_payload)})")
    result = router.generate(spam_payload)
    print(f"Result Confidence: {result.confidence}")
    print(f"Result Metadata: {result.metadata}")
    
    if result.metadata.get("silenced") and "Compression Trap" in result.metadata.get("reasoning", ""):
        print("PASS: Spam payload silenced by Compression Trap.")
    else:
        print("FAIL: Spam payload NOT silenced!")

if __name__ == "__main__":
    verify()
