"""Test plan: map a component type to a jig, related application circuits, and metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .config import TESTPLAN_MAP


@dataclass(frozen=True)
class TestPlan:
    type: str
    jig: str | None
    circuits: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "jig": self.jig,
            "circuits": self.circuits,
            "metrics": self.metrics,
        }


@lru_cache(maxsize=1)
def _load_map(path: str = str(TESTPLAN_MAP)) -> dict[str, Any]:
    return dict(yaml.safe_load(Path(path).read_text()))


def plan_for(component_type: str) -> TestPlan:
    entry = _load_map().get(component_type) or _load_map()["unknown"]
    return TestPlan(
        type=component_type,
        jig=entry.get("jig"),
        circuits=[str(c) for c in entry.get("circuits", [])],
        metrics=[str(m) for m in entry.get("metrics", [])],
    )
