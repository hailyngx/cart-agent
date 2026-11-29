"""The ONLY place the Anthropic SDK is called. Logs tokens, $ and latency for every call."""
from __future__ import annotations

import time

import anthropic

# USD per million tokens. List prices, cached 2026-11 (re-check before quoting $ in the presentation).
# cache_write is an ASSUMPTION (1.25x input, the 5-minute-TTL multiplier), not a quoted price.
PRICES = {
    "claude-opus-5-5":   {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write": 5.00},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write": 2.50},
    "claude-haiku-5-5":  {"input": 0.10, "output": 0.50, "cache_read": 0.01, "cache_write": 0.125},
}


def _n(usage, name: str) -> int:
    return getattr(usage, name, 0) or 0


class LLM:
    def __init__(self, client=None) -> None:
        # Zero-arg constructor resolves credentials from env. SDK default retries (2) handle 429/5xx.
        self.client = client if client is not None else anthropic.Anthropic()
        self.calls: list = []

    def create(self, timeout=None, **kwargs):
        t0 = time.time()
        if timeout is not None and hasattr(self.client, "with_options"):
            resp = self.client.with_options(timeout=timeout, max_retries=1).messages.create(**kwargs)
        else:  # e.g. test fakes: no per-request options
            resp = self.client.messages.create(**kwargs)
        latency = time.time() - t0
        u = getattr(resp, "usage", None)
        model = kwargs.get("model")
        entry = {
            "model": model,
            "input_tokens": _n(u, "input_tokens"),
            "output_tokens": _n(u, "output_tokens"),
            "cache_creation_input_tokens": _n(u, "cache_creation_input_tokens"),
            "cache_read_input_tokens": _n(u, "cache_read_input_tokens"),
            "latency_s": round(latency, 3),
            "stop_reason": getattr(resp, "stop_reason", None),
        }
        entry["cost_usd"] = self._cost(model, entry)
        self.calls.append(entry)
        return resp

    @staticmethod
    def _cost(model, e: dict) -> float:
        p = PRICES.get(model)
        if p is None:
            return 0.0  # unknown model: cost not tracked (add it to PRICES)
        return (e["input_tokens"] * p["input"] + e["output_tokens"] * p["output"]
                + e["cache_read_input_tokens"] * p["cache_read"]
                + e["cache_creation_input_tokens"] * p["cache_write"]) / 1_000_000

    @property
    def total_cost(self) -> float:
        return sum(c["cost_usd"] for c in self.calls)

    @property
    def n_calls(self) -> int:
        return len(self.calls)

    def usage(self) -> dict:
        return {
            "llm_calls": self.n_calls,
            "cost_usd": round(self.total_cost, 6),
            "input_tokens": sum(c["input_tokens"] for c in self.calls),
            "output_tokens": sum(c["output_tokens"] for c in self.calls),
            "cache_read_input_tokens": sum(c["cache_read_input_tokens"] for c in self.calls),
            "cache_creation_input_tokens": sum(c["cache_creation_input_tokens"] for c in self.calls),
            "llm_latency_s": round(sum(c["latency_s"] for c in self.calls), 3),
        }
