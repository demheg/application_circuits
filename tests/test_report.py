"""Tests for report assembly (simulation disabled -> fully deterministic)."""

from __future__ import annotations

import json

from we_model_tester.classify import classify
from we_model_tester.report import build_report, write_report
from we_model_tester.testplan import plan_for, select_application

BEAD_ENTRY = {
    "lib_file": "WE-CBF.lib",
    "kinds": "SMT EMI Suppression Ferrite Bead",
    "matchcode": "WE-CBF",
    "subckt": "1206_742792121_300ohm",
    "node_count": 2,
    "encrypted": False,
}

CATALOG = {
    "tc02_cohn_bandpass.asc": {
        "passive_slots": {
            "L1": {"symbol": "ind", "value": "{L}", "value_si": None},
        }
    },
    "tc01_lc_ladder_lowpass.asc": {
        "passive_slots": {
            "L1": {"symbol": "ind", "value": "16m", "value_si": 16e-3},
            "C1": {"symbol": "cap", "value": "5725p", "value_si": 5725e-12},
        }
    },
}


def test_select_application_prefers_closest_value():
    plan = plan_for("chip_bead_ferrite")
    # Cohn L1 value unknown, passive L1 = 16mH; bead value 300 (ohm, no match
    # against henries in a strict sense, but selection must stay deterministic)
    selected = select_application(plan, CATALOG, part_value_si=300.0)
    assert selected is not None
    app, _slot = selected
    assert app.circuit == "tc02_cohn_bandpass.asc"  # unknown value -> earlier in file order


def test_select_application_symbol_mismatch_skipped():
    plan = plan_for("mlcc")  # wants cap slots
    selected = select_application(plan, CATALOG, part_value_si=1e-9)
    assert selected is not None
    app, _slot = selected
    assert app.slot == "C1"


def test_report_skips_simulation_when_disabled(tmp_path):
    result = classify("742792121", inventory_entry=BEAD_ENTRY, metadata=None)
    report = build_report(
        classification=result,
        plan=plan_for(result.type),
        inventory_entry=BEAD_ENTRY,
        metadata=None,
        catalog=CATALOG,
        simulate=False,
    )
    assert report["article"] == "742792121"
    assert report["classification"]["type"] == "chip_bead_ferrite"
    assert report["simulation"]["status"] == "skipped"
    out = write_report(report, tmp_path)
    assert json.loads(out.read_text()) == report


def test_report_skips_when_no_application_for_type():
    entry = {"kinds": "Push-Pull Transformers", "node_count": 6}
    result = classify("750315240", inventory_entry=entry, metadata=None)
    report = build_report(
        classification=result,
        plan=plan_for(result.type),
        inventory_entry=entry,
        metadata=None,
        catalog=CATALOG,
        simulate=True,
    )
    assert report["simulation"]["status"] == "skipped"
    assert "no application circuit" in report["simulation"]["reason"]
