"""
L2 LLM Generator - Full language model inference for complex queries.

This generator handles complex queries requiring deep understanding:
- Qwen 0.6B model integration
- Int8 quantization for speed
- Streaming support for long responses
- Configurable generation parameters

Target latency: <500ms P95 (with int8 quantization)
"""

import time
from typing import Any, Iterator

import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TextIteratorStreamer,
)

from .base import Generator, GenerationResult


class L2LLMGenerator(Generator):
    """
    Level 2 generator using Qwen 0.6B language model.

    Handles complex queries requiring deep understanding and generation.
    Uses int8 quantization for faster inference while maintaining quality.
    """

    def __init__(
        self,
        model_name: str = "Qwen/Qwen2-0.5B-Instruct",
        device: str | None = None,
        quantize: bool = True,
        max_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> None:
        """
        Initialize the L2 LLM generator.

        Args:
            model_name: HuggingFace model identifier
            device: Device to run on ('cuda', 'mps', 'cpu', or None for auto)
            quantize: Whether to use int8 quantization
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature (higher = more random)
            top_p: Nucleus sampling parameter
        """
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.top_p = top_p

        # Determine device
        if device is None:
            if torch.cuda.is_available():
                self.device = "cuda"
            elif torch.backends.mps.is_available():
                self.device = "mps"
            else:
                self.device = "cpu"
        else:
            self.device = device

        # Load model and tokenizer
        self._available = False
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(
                model_name, trust_remote_code=True
            )

            if quantize and self.device == "cuda":
                # Use bitsandbytes for int8 quantization (CUDA only)
                quantization_config = BitsAndBytesConfig(
                    load_in_8bit=True,
                    llm_int8_threshold=6.0,
                )
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    quantization_config=quantization_config,
                    device_map="auto",
                    trust_remote_code=True,
                )
            else:
                # Standard loading
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                    trust_remote_code=True,
                )
                self.model.to(self.device)

            self.model.eval()
            self._available = True

        except Exception as e:
            # Model loading failed - generator unavailable
            self._available = False
            self._load_error = str(e)

    def generate(
        self, query: str, context: dict[str, Any] | None = None
    ) -> GenerationResult:
        """
        Generate a response using the LLM.

        Args:
            query: Input query string
            context: Optional context (system_prompt, conversation_history, etc.)

        Returns:
            GenerationResult with LLM-generated response
        """
        if not self._available:
            return GenerationResult(
                output="",
                confidence=0.0,
                latency_ms=0.0,
                metadata={
                    "level": "L2",
                    "error": "model_unavailable",
                    "load_error": getattr(self, "_load_error", "unknown"),
                },
            )

        start_time = time.perf_counter()

        # Build prompt from query and context
        system_prompt = (
            context.get("system_prompt") if context else None
        ) or "You are a helpful AI assistant."
        
        # Format as chat messages
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ]

        # Add conversation history if provided
        if context and "history" in context:
            history_messages = []
            for msg in context["history"]:
                history_messages.append(msg)
            messages = [messages[0]] + history_messages + [messages[1]]

        # Apply chat template
        try:
            prompt = self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        except Exception:
            # Fallback if chat template not available
            prompt = f"{system_prompt}\n\nUser: {query}\nAssistant:"

        # Tokenize
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)

        # Generate
        try:
            with torch.no_grad():
                # Handle both dict-like and object-like tokenizer outputs
                if hasattr(inputs, 'input_ids'):
                    # Object-like output (from transformers)
                    outputs = self.model.generate(
                        input_ids=inputs.input_ids,
                        max_new_tokens=self.max_tokens,
                        temperature=self.temperature,
                        top_p=self.top_p,
                        do_sample=True,
                        pad_token_id=self.tokenizer.eos_token_id,
                    )
                    input_length = inputs.input_ids.shape[1]
                else:
                    # Dict-like output (older API or mocks)
                    outputs = self.model.generate(
                        **inputs,
                        max_new_tokens=self.max_tokens,
                        temperature=self.temperature,
                        top_p=self.top_p,
                        do_sample=True,
                        pad_token_id=self.tokenizer.eos_token_id,
                    )
                    input_length = inputs["input_ids"].shape[1]

            # Decode
            generated_text = self.tokenizer.decode(
                outputs[0][input_length:], skip_special_tokens=True
            )

            latency_ms = (time.perf_counter() - start_time) * 1000

            # Calculate confidence (heuristic based on output length and coherence)
            confidence = self._estimate_confidence(generated_text, query)

            return GenerationResult(
                output=generated_text.strip(),
                confidence=confidence,
                latency_ms=latency_ms,
                metadata={
                    "level": "L2",
                    "model": self.model_name,
                    "device": self.device,
                    "tokens_generated": len(outputs[0]) - inputs.input_ids.shape[1],
                    "temperature": self.temperature,
                    "top_p": self.top_p,
                },
            )

        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return GenerationResult(
                output="",
                confidence=0.0,
                latency_ms=latency_ms,
                metadata={
                    "level": "L2",
                    "error": "generation_failed",
                    "error_message": str(e),
                },
            )

    def generate_stream(
        self, query: str, context: dict[str, Any] | None = None
    ) -> Iterator[str]:
        """
        Generate a response with streaming (token-by-token).

        Args:
            query: Input query string
            context: Optional context

        Yields:
            Generated tokens as they are produced
        """
        if not self._available:
            yield "[Model unavailable]"
            return

        # Build prompt (same as generate)
        system_prompt = (
            context.get("system_prompt") if context else None
        ) or "You are a helpful AI assistant."
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ]

        try:
            prompt = self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        except Exception:
            prompt = f"{system_prompt}\n\nUser: {query}\nAssistant:"

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)

        # Create streamer
        streamer = TextIteratorStreamer(
            self.tokenizer, skip_prompt=True, skip_special_tokens=True
        )

        # Generate in separate thread (streamer requires this)
        import threading

        generation_kwargs = {
            **inputs,
            "max_new_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "do_sample": True,
            "pad_token_id": self.tokenizer.eos_token_id,
            "streamer": streamer,
        }

        thread = threading.Thread(target=self.model.generate, kwargs=generation_kwargs)
        thread.start()

        # Yield tokens as they arrive
        for text in streamer:
            yield text

        thread.join()

    def is_available(self) -> bool:
        """Check if the LLM is loaded and available."""
        return self._available

    def _estimate_confidence(self, output: str, query: str) -> float:
        """
        Estimate confidence based on output characteristics.

        Args:
            output: Generated output
            query: Original query

        Returns:
            Confidence score between 0 and 1
        """
        if not output:
            return 0.0

        # Base confidence for LLM
        confidence = 0.7

        # Boost if output is substantial
        if len(output) > 50:
            confidence += 0.1

        # Boost if output is well-structured (has punctuation)
        if any(c in output for c in ".!?"):
            confidence += 0.05

        # Penalize if very short compared to query
        if len(output) < len(query) / 2:
            confidence -= 0.1

        return max(0.0, min(1.0, confidence))

    def get_stats(self) -> dict[str, Any]:
        """Get model statistics and configuration."""
        stats = {
            "model_name": self.model_name,
            "device": self.device,
            "available": self._available,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
        }

        if self._available:
            # Add model size info
            total_params = sum(p.numel() for p in self.model.parameters())
            stats["total_parameters"] = total_params
            stats["parameters_millions"] = total_params / 1_000_000

        return stats
