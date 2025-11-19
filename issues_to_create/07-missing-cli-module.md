---
title: "Feature: Implement Missing CLI Module"
labels: ["enhancement", "feature", "medium-priority"]
---

## Description
The `pyproject.toml` defines a CLI entry point `silence = "silence.cli:main"` at line 107, but the `silence/cli.py` module doesn't exist.

## Impact
- After installation, running `silence` command fails with `ModuleNotFoundError`
- Misleading to users expecting a CLI interface
- Inconsistency between package metadata and actual implementation

## Expected Behavior
After `pip install -e .`, users should be able to run:
```bash
silence "How do I convert a list to a set in Python?"
```

## Recommended Implementation

Create `silence/cli.py` with the following features:

### Basic CLI Structure
```python
"""Command-line interface for Silence."""
import argparse
import json
import sys
from typing import Optional

from silence import Router, SilenceEngine
from silence.core.router import GenerationLevel


def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Silence - Multi-level AI inference system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  silence "How do I convert a list to a set?"
  silence "Python list comprehension" --level L1
  silence "complex query" --context '{"domain": "python"}'
        """,
    )
    
    parser.add_argument(
        "query",
        help="Query to process"
    )
    
    parser.add_argument(
        "--level",
        choices=["L0", "L1", "L2"],
        help="Force specific generation level"
    )
    
    parser.add_argument(
        "--context",
        type=str,
        help="Context as JSON string"
    )
    
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)"
    )
    
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output with metadata"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0"
    )
    
    args = parser.parse_args()
    
    # Parse context if provided
    context = None
    if args.context:
        try:
            context = json.loads(args.context)
        except json.JSONDecodeError:
            print(f"Error: Invalid JSON in --context", file=sys.stderr)
            sys.exit(1)
    
    # Initialize router
    router = Router()
    
    try:
        # Generate response
        result = router.generate(args.query, context=context)
        
        # Format output
        if args.format == "json":
            output = {
                "query": args.query,
                "response": result.output,
                "level": result.level.value,
                "confidence": result.confidence,
                "metadata": result.metadata,
            }
            print(json.dumps(output, indent=2))
        else:
            print(result.output)
            if args.verbose:
                print(f"\nLevel: {result.level.value}")
                print(f"Confidence: {result.confidence:.2f}")
                print(f"Latency: {result.latency_ms:.2f}ms")
    
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
```

### Additional Features to Consider
- Interactive mode (`silence --interactive`)
- Config file support (`~/.silence/config.yaml`)
- History tracking
- Output caching
- Streaming mode for long responses

## Testing
Add tests in `tests/test_cli.py`:
```python
import pytest
from silence.cli import main

def test_cli_basic_query(capsys):
    """Test basic CLI query."""
    # Implementation
    
def test_cli_json_output(capsys):
    """Test JSON output format."""
    # Implementation
```
