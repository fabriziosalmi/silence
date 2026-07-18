"""
L1 Template Generator - Advanced template-based responses with logic.

This generator handles moderately complex queries using:
- Jinja2 templates with conditional logic
- Slot filling with type validation
- Context-aware responses
- Fallback mechanism for partial matches

Target latency: <50ms P95
"""

import time
from typing import Any

from jinja2 import Environment, Template, TemplateSyntaxError

from .base import GenerationResult, Generator


class L1TemplateGenerator(Generator):
    """
    Level 1 generator using advanced Jinja2 templates.

    Handles moderately complex queries with template-based logic,
    slot filling, and context awareness. Faster than LLM but more
    flexible than L0.
    """

    def __init__(self) -> None:
        """Initialize the L1 generator with Jinja2 environment."""
        self._available = True
        # Templates render plain-text / code answers, not HTML. Autoescaping would
        # corrupt code output and there is no HTML sink, so it is intentionally off.
        self._env = Environment(autoescape=False)  # nosec B701

        # Template library: key -> (template_str, slot_schema)
        self._templates: dict[str, tuple[str, dict[str, type]]] = {
            "code_explanation": (
                """To {{ action }} in {{ language }}:

```{{ language }}
{{ code_example }}
```

{% if notes %}
**Notes:**
{% for note in notes %}
- {{ note }}
{% endfor %}
{% endif %}

{% if complexity == 'advanced' %}
This is an advanced pattern. Make sure you understand the basics first.
{% endif %}""",
                {
                    "action": str,
                    "language": str,
                    "code_example": str,
                    "notes": list,
                    "complexity": str,
                },
            ),
            "function_signature": (
                """The `{{ function_name }}` function signature:

```{{ language }}
{{ signature }}
```

**Parameters:**
{% for param in parameters %}
- `{{ param.name }}` ({{ param.type }}): {{ param.description }}
{% endfor %}

**Returns:** {{ return_type }}

{% if example %}
**Example:**
```{{ language }}
{{ example }}
```
{% endif %}""",
                {
                    "function_name": str,
                    "language": str,
                    "signature": str,
                    "parameters": list,
                    "return_type": str,
                    "example": str,
                },
            ),
            "error_explanation": (
                """**{{ error_type }}**: {{ error_message }}

**Common Causes:**
{% for cause in causes %}
- {{ cause }}
{% endfor %}

**Solutions:**
{% for solution in solutions %}
{{ loop.index }}. {{ solution }}
{% endfor %}

{% if prevention %}
**Prevention:**
{{ prevention }}
{% endif %}""",
                {
                    "error_type": str,
                    "error_message": str,
                    "causes": list,
                    "solutions": list,
                    "prevention": str,
                },
            ),
            "comparison": (
                """**{{ item_a }} vs {{ item_b }}**

{% if similarities %}
**Similarities:**
{% for sim in similarities %}
- {{ sim }}
{% endfor %}
{% endif %}

**Differences:**
{% for diff in differences %}
- {{ diff }}
{% endfor %}

{% if recommendation %}
**Recommendation:** {{ recommendation }}
{% endif %}""",
                {
                    "item_a": str,
                    "item_b": str,
                    "similarities": list,
                    "differences": list,
                    "recommendation": str,
                },
            ),
            "workflow_steps": (
                """**{{ workflow_name }}**

{% if description %}
{{ description }}
{% endif %}

**Steps:**
{% for step in steps %}
{{ loop.index }}. **{{ step.title }}**
   {{ step.description }}
   {% if step.command %}
   ```bash
   {{ step.command }}
   ```
   {% endif %}
{% endfor %}

{% if tips %}
**Tips:**
{% for tip in tips %}
- {{ tip }}
{% endfor %}
{% endif %}""",
                {
                    "workflow_name": str,
                    "description": str,
                    "steps": list,
                    "tips": list,
                },
            ),
        }

        # Pre-compiled templates
        self._compiled: dict[str, Template] = {}
        for key, (template_str, _) in self._templates.items():
            try:
                self._compiled[key] = self._env.from_string(template_str)
            except TemplateSyntaxError as e:
                # Log error but continue
                self._compiled[key] = self._env.from_string(f"Template error: {e}")

    def generate(self, query: str, context: dict[str, Any] | None = None) -> GenerationResult:
        """
        Generate a response using template rendering.

        Args:
            query: Input query string
            context: Context with template_key and slot values

        Returns:
            GenerationResult with rendered template
        """
        start_time = time.perf_counter()

        if not context:
            return self._no_match(time.perf_counter() - start_time)

        # Extract template key from context
        template_key = context.get("template_key")
        if not template_key or template_key not in self._compiled:
            return self._no_match(time.perf_counter() - start_time)

        # Get template and schema
        template = self._compiled[template_key]
        _, schema = self._templates[template_key]

        # Validate and extract slots from context
        slots = context.get("slots", {})
        validation_result = self._validate_slots(slots, schema)

        if not validation_result["valid"]:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return GenerationResult(
                output="",
                confidence=0.3,
                latency_ms=latency_ms,
                metadata={
                    "level": "L1",
                    "template_key": template_key,
                    "validation_errors": validation_result["errors"],
                },
            )

        # Render template with slots
        try:
            output = template.render(**slots)
            latency_ms = (time.perf_counter() - start_time) * 1000

            # Calculate confidence based on slot completeness
            required_slots = sum(1 for k, v in schema.items() if v is not str or k in slots)
            provided_slots = len(slots)
            confidence = min(0.85, 0.6 + (provided_slots / max(required_slots, 1)) * 0.25)

            return GenerationResult(
                output=output.strip(),
                confidence=confidence,
                latency_ms=latency_ms,
                metadata={
                    "level": "L1",
                    "template_key": template_key,
                    "slots_provided": provided_slots,
                    "slots_required": required_slots,
                },
            )

        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return GenerationResult(
                output="",
                confidence=0.0,
                latency_ms=latency_ms,
                metadata={
                    "level": "L1",
                    "template_key": template_key,
                    "error": str(e),
                },
            )

    def is_available(self) -> bool:
        """Check if L1 generator is available."""
        return self._available

    def add_template(self, key: str, template_str: str, schema: dict[str, type]) -> None:
        """
        Add a new template to the library.

        Args:
            key: Unique template identifier
            template_str: Jinja2 template string
            schema: Slot schema with expected types
        """
        try:
            compiled = self._env.from_string(template_str)
            self._templates[key] = (template_str, schema)
            self._compiled[key] = compiled
        except TemplateSyntaxError as e:
            raise ValueError(f"Invalid template syntax: {e}") from e

    def remove_template(self, key: str) -> bool:
        """
        Remove a template from the library.

        Args:
            key: Template identifier

        Returns:
            True if removed, False if not found
        """
        if key in self._templates:
            del self._templates[key]
            del self._compiled[key]
            return True
        return False

    def get_template_keys(self) -> list[str]:
        """Get list of available template keys."""
        return list(self._templates.keys())

    def _validate_slots(self, slots: dict[str, Any], schema: dict[str, type]) -> dict[str, Any]:
        """
        Validate slots against schema.

        Args:
            slots: Provided slot values
            schema: Expected slot types

        Returns:
            Validation result with valid flag and errors
        """
        errors = []

        for slot_name, expected_type in schema.items():
            if slot_name not in slots:
                # Optional slots are OK (will use default in template)
                continue

            value = slots[slot_name]

            # Type checking
            if expected_type is list and not isinstance(value, list):
                errors.append(f"Slot '{slot_name}' must be a list, got {type(value).__name__}")
            elif expected_type is str and not isinstance(value, str):
                errors.append(f"Slot '{slot_name}' must be a string, got {type(value).__name__}")
            elif expected_type is dict and not isinstance(value, dict):
                errors.append(f"Slot '{slot_name}' must be a dict, got {type(value).__name__}")

        return {"valid": len(errors) == 0, "errors": errors}

    def _no_match(self, elapsed: float) -> GenerationResult:
        """Return a no-match result."""
        return GenerationResult(
            output="",
            confidence=0.0,
            latency_ms=elapsed * 1000,
            metadata={
                "level": "L1",
                "match_type": "none",
                "reason": "no_template_match",
            },
        )

    def get_stats(self) -> dict[str, Any]:
        """Get statistics about loaded templates."""
        return {
            "total_templates": len(self._templates),
            "template_keys": list(self._templates.keys()),
            "compiled_templates": len(self._compiled),
        }
