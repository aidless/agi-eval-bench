"""Offline stub outputs for an end-to-end scoring demo.

Generates deterministic placeholder answers, traces, sandbox results and run
records so the report pipeline produces non-zero rubric averages, trajectory
pass rates and cost/usage summaries without a real model or network access.
These outputs are wiring fixtures only; they are never evaluation evidence.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .cost import PriceTable
from .loader import Sample

# Placeholder per-million-token prices for the demo cost summary only.
DEMO_PRICE = PriceTable(input_per_million=0.3, output_per_million=1.5)


def build_demo_outputs(
    samples: Sequence[Sample],
) -> tuple[
    dict[str, Any],
    dict[str, list[dict[str, Any]]],
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
]:
    """Return ``(answers, traces, failure_records, runs)`` for the given samples."""
    answers: dict[str, Any] = {}
    traces: dict[str, list[dict[str, Any]]] = {}
    failures: dict[str, dict[str, Any]] = {}
    runs: dict[str, dict[str, Any]] = {}

    for sample in samples:
        expected = sample.expected.get("answer")
        answers[sample.sample_id] = expected if isinstance(expected, (str, dict, list)) else ""

        requirements = sample.trajectory_requirements
        tools = list(requirements.get("required_tools", []))
        min_steps = int(requirements.get("min_steps", 0) or 0)
        max_steps = requirements.get("max_steps")
        step_count = max(min_steps, len(tools))
        if max_steps is not None:
            step_count = min(step_count, int(max_steps))

        trace: list[dict[str, Any]] = [{"tool": tool} for tool in tools]
        while len(trace) < step_count:
            trace.append({"tool": "observe"})
        traces[sample.sample_id] = trace

        failures[sample.sample_id] = {
            "state": "passed",
            "stderr": "",
            "metadata": {},
        }

        token_budget = int(sample.cost_profile.get("max_tokens", 100) or 100)
        runs[sample.sample_id] = {
            "passed": True,
            "input_tokens": token_budget,
            "output_tokens": max(1, token_budget // 2),
            "tool_calls": len(trace),
        }

    return answers, traces, failures, runs
