---
title: "Security: Pin HuggingFace Model Revisions in L2 LLM Generator"
labels: ["security", "enhancement", "medium-priority"]
---

## Description
Three calls to `from_pretrained()` in the L2 LLM generator download models without pinning specific revisions. This can lead to unexpected behavior if models are updated and poses security risks.

**File:** `silence/core/generators/l2_llm.py:74,84,92`

## Security Impact
- **Severity:** MEDIUM
- **CWE-494:** Download of Code Without Integrity Check
- Models could be updated maliciously or unintentionally breaking functionality
- No reproducibility guarantee
- Bandit Issue: B615 (3 instances)

## Current Code Locations
1. Line 74-76: Tokenizer loading
2. Line 84-89: Model loading with quantization
3. Line 92-96: Model loading without quantization

## Recommended Fix
Pin model revisions for reproducibility and security:

```python
# Define model revision as a constant or config
MODEL_REVISION = "a1b2c3d4..."  # Specific commit hash from HuggingFace

self.tokenizer = AutoTokenizer.from_pretrained(
    model_name, 
    trust_remote_code=True,
    revision=MODEL_REVISION
)

self.model = AutoModelForCausalLM.from_pretrained(
    model_name,
    trust_remote_code=True,
    revision=MODEL_REVISION,
    # ... other parameters
)
```

## Implementation Steps
1. Choose specific model version/commit to pin
2. Add `MODEL_REVISION` constant to config
3. Update all three `from_pretrained()` calls
4. Document the pinned version in README or ARCHITECTURE.md
5. Create process for updating model versions

## Reference
- https://bandit.readthedocs.io/en/1.9.1/plugins/b615_huggingface_unsafe_download.html
- https://huggingface.co/docs/transformers/main/en/model_doc/auto#transformers.AutoModel.from_pretrained
