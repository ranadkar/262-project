"""Exposure ablation. The turn selector takes no state or tool information."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("frozen_original_exposure", ROOT / "snapshots/original_exposure.py")
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
STRATEGIES = ("fixed_name_masked", "turn_schedule", "contract_adaptive")


class TurnSchedule:
    """Zero-based model request 0: names. All later requests: full schemas.

    No contract state, schemas, failures, tool count, or task data is accepted.
    """
    def __init__(self):
        self.request_index = 0

    def next_mode(self):
        index = self.request_index
        self.request_index += 1
        return "names" if index == 0 else "full"


class Exposure:
    def __init__(self, strategy):
        assert strategy in STRATEGIES
        self.strategy = strategy
        # Identical diagnostic computation for every arm. It never selects the
        # schedule's mode; the selector above receives only its internal counter.
        self.observer = original.Exposure("name_masked_approx")
        self.delegate = None if strategy == "turn_schedule" else original.Exposure(
            "adaptive" if strategy == "contract_adaptive" else "name_masked_approx")
        self.schedule = TurnSchedule() if strategy == "turn_schedule" else None
        self.mode = "names"

    def choose(self, tools, state_key, failures):
        _, diagnostic = self.observer.choose(tools, state_key, failures)
        if self.delegate is not None:
            exposed, decision = self.delegate.choose(tools, state_key, failures)
        else:
            mode = self.schedule.next_mode()
            decision = {"exposure_mode": mode, "exposure_switched": mode != self.mode,
                        "decision_reasons": ["fixed_request_index_schedule"],
                        "schedule_request_index": self.schedule.request_index - 1}
            ordered = sorted(tools, key=lambda t: t["name"])
            exposed = ordered if mode == "full" else [original.skeleton(t) for t in ordered]
            exposed = json.loads(original.stable(exposed))
            self.mode = mode
        return exposed, {**diagnostic, **decision, "selector_reads_contract_state": self.strategy == "contract_adaptive"}
