"""Test plan: map a component type to shipped application circuits and select
the circuit/slot whose nominal value is closest to the part's primary value."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .config import TESTPLAN_MAP
from .values import SLOT_KIND


@dataclass(frozen=True)
class Application:
    circuit: str
    slots: tuple[str, ...]
    probe: str
    note: str = ""

    @property
    def slot(self) -> str:
        """First (or only) slot instance name."""
        return self.slots[0]

    def as_dict(self) -> dict[str, Any]:
        return {
            "circuit": self.circuit,
            "slots": list(self.slots),
            "probe": self.probe,
            "note": self.note,
        }


@dataclass(frozen=True)
class TestPlan:
    type: str
    slot_symbol: str | None = None
    applications: tuple[Application, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "slot_symbol": self.slot_symbol,
            "applications": [a.as_dict() for a in self.applications],
        }


@lru_cache(maxsize=1)
def _load_map(path: str = str(TESTPLAN_MAP)) -> dict[str, Any]:
    return dict(yaml.safe_load(Path(path).read_text()))


def plan_for(component_type: str) -> TestPlan:
    entry = _load_map().get(component_type) or {}
    return TestPlan(
        type=component_type,
        slot_symbol=entry.get("slot_symbol"),
        applications=tuple(
            Application(
                circuit=str(a["circuit"]),
                slots=((str(a["slot"]),) if "slot" in a else tuple(str(s) for s in a["slots"])),
                probe=str(a["probe"]),
                note=str(a.get("note", "")),
            )
            for a in entry.get("applications", [])
        ),
    )


def select_application(
    plan: TestPlan,
    catalog: dict[str, Any] | None,
    part_value_si: float | None,
    part_kind: str | None = None,
) -> tuple[Application, dict[str, Any]] | None:
    """Pick the application whose slot matches slot_symbol and whose nominal
    value is closest (log scale) to the part value. Value distance is only
    used when part and slot share the same physical quantity (F/H/ohm);
    unknown or mismatched quantities fall back to the order in
    testplan_map.yaml, keeping selection deterministic."""
    best: tuple[tuple[float, float], Application, dict[str, Any]] | None = None
    for app in plan.applications:
        entry = (catalog or {}).get(app.circuit)
        if entry is None:
            continue
        catalog_slots = entry.get("passive_slots") or {}
        slot_info = catalog_slots.get(app.slot)
        if slot_info is None or any(s not in catalog_slots for s in app.slots):
            continue
        if plan.slot_symbol and any(
            catalog_slots[s].get("symbol") != plan.slot_symbol for s in app.slots
        ):
            continue
        slot_value = slot_info.get("value_si")
        slot_kind = SLOT_KIND.get(str(slot_info.get("symbol")))
        if (
            part_value_si
            and slot_value
            and part_kind is not None
            and part_kind == slot_kind
            and part_value_si > 0
            and slot_value > 0
        ):
            key = (0.0, abs(math.log10(part_value_si / slot_value)))
        else:
            key = (1.0, 0.0)
        if best is None or key < best[0]:
            best = (key, app, slot_info)
    if best is None:
        return None
    return best[1], best[2]
