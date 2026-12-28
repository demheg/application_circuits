"""Per-component JSON report assembly."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .classify import Classification
from .runner import SimulationError, run_in_application
from .testplan import TestPlan, select_application
from .values import parse_we_model


def build_report(
    classification: Classification,
    plan: TestPlan,
    inventory_entry: dict[str, Any] | None,
    metadata: dict[str, Any] | None,
    catalog: dict[str, Any] | None = None,
    simulate: bool = True,
    work_root: Path | None = None,
) -> dict[str, Any]:
    parsed_value = (
        parse_we_model(str(inventory_entry["subckt"]))
        if inventory_entry and inventory_entry.get("subckt")
        else None
    )
    part_value = parsed_value[0] if parsed_value else None
    part_kind = parsed_value[1] if parsed_value else None
    selection = select_application(plan, catalog, part_value, part_kind)

    simulation: dict[str, Any]
    if not simulate:
        simulation = {"status": "skipped", "reason": "simulation disabled"}
    elif not inventory_entry:
        simulation = {"status": "skipped", "reason": "no LTspice model found for article"}
    elif inventory_entry.get("encrypted"):
        simulation = {"status": "skipped", "reason": "encrypted model cannot be inspected"}
    elif not plan.applications:
        simulation = {
            "status": "skipped",
            "reason": f"no application circuit mapped for type {plan.type!r}",
        }
    elif selection is None:
        simulation = {
            "status": "skipped",
            "reason": "no application circuit with a compatible slot found",
        }
    elif inventory_entry.get("node_count") != 2 * len(selection[0].slots):
        application = selection[0]
        simulation = {
            "status": "skipped",
            "reason": f"model has {inventory_entry.get('node_count')} nodes but the "
            f"selected slot ({', '.join(application.slots)} in {application.circuit}) "
            f"takes {2 * len(application.slots)}",
        }
    else:
        application, slot_info = selection
        try:
            simulation = run_in_application(
                subckt=str(inventory_entry["subckt"]),
                lib_file=str(inventory_entry["lib_file"]),
                application=application.as_dict(),
                work_dir=work_root / classification.article if work_root else None,
            )
            simulation["part_value_si"] = part_value
            simulation["slot_nominal"] = slot_info
        except SimulationError as exc:
            simulation = {"status": "error", "reason": str(exc)}

    return {
        "article": classification.article,
        "classification": classification.as_dict(),
        "testplan": plan.as_dict(),
        "model": inventory_entry,
        "metadata": metadata,
        "simulation": simulation,
    }


def write_report(report: dict[str, Any], reports_dir: Path) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / f"{report['article']}.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return out
