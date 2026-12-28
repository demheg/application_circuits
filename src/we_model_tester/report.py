"""Per-component JSON report assembly."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .classify import Classification
from .runner import SimulationError, run_ac_impedance
from .testplan import TestPlan


def build_report(
    classification: Classification,
    plan: TestPlan,
    inventory_entry: dict[str, Any] | None,
    metadata: dict[str, Any] | None,
    catalog: dict[str, Any] | None = None,
    simulate: bool = True,
    work_root: Path | None = None,
) -> dict[str, Any]:
    related = []
    for circuit in plan.circuits:
        entry: dict[str, Any] = {"path": circuit}
        if catalog and circuit in catalog:
            info = catalog[circuit]
            entry.update(
                {
                    "category": info.get("category"),
                    "analyses": info.get("analyses"),
                    "description": info.get("description"),
                }
            )
        related.append(entry)

    simulation: dict[str, Any]
    if not simulate:
        simulation = {"status": "skipped", "reason": "simulation disabled"}
    elif plan.jig is None:
        simulation = {"status": "skipped", "reason": f"no jig defined for type {plan.type!r}"}
    elif not inventory_entry:
        simulation = {"status": "skipped", "reason": "no LTspice model found for article"}
    elif inventory_entry.get("node_count") != 2:
        simulation = {
            "status": "skipped",
            "reason": f"jig {plan.jig!r} supports 2-terminal models only, "
            f"model has {inventory_entry.get('node_count')} nodes",
        }
    elif inventory_entry.get("encrypted"):
        simulation = {"status": "skipped", "reason": "encrypted model cannot be inspected"}
    else:
        try:
            simulation = run_ac_impedance(
                subckt=str(inventory_entry["subckt"]),
                lib_file=str(inventory_entry["lib_file"]),
                work_dir=work_root / classification.article if work_root else None,
            )
        except SimulationError as exc:
            simulation = {"status": "error", "reason": str(exc)}

    return {
        "article": classification.article,
        "classification": classification.as_dict(),
        "testplan": plan.as_dict(),
        "model": inventory_entry,
        "metadata": metadata,
        "related_application_circuits": related,
        "simulation": simulation,
    }


def write_report(report: dict[str, Any], reports_dir: Path) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / f"{report['article']}.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return out
