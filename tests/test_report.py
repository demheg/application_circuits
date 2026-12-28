"""Tests for report assembly (simulation disabled -> fully deterministic)."""

from __future__ import annotations

import json

from we_model_tester.classify import classify
from we_model_tester.report import build_report, write_report
from we_model_tester.testplan import plan_for


def test_report_skips_simulation_when_disabled(tmp_path):
    entry = {
        "lib_file": "WE-CBF.lib",
        "kinds": "SMT EMI Suppression Ferrite Bead",
        "matchcode": "WE-CBF",
        "subckt": "742792121",
        "node_count": 2,
        "encrypted": False,
    }
    result = classify("742792121", inventory_entry=entry, metadata=None)
    report = build_report(
        classification=result,
        plan=plan_for(result.type),
        inventory_entry=entry,
        metadata=None,
        catalog=None,
        simulate=False,
    )
    assert report["article"] == "742792121"
    assert report["classification"]["type"] == "chip_bead_ferrite"
    assert report["simulation"]["status"] == "skipped"
    out = write_report(report, tmp_path)
    loaded = json.loads(out.read_text())
    assert loaded == report


def test_report_skips_when_no_jig_for_type():
    result = classify(
        "750315240",
        inventory_entry={"kinds": "Push-Pull Transformers", "node_count": 6},
        metadata=None,
    )
    report = build_report(
        classification=result,
        plan=plan_for(result.type),
        inventory_entry={"kinds": "Push-Pull Transformers", "node_count": 6},
        metadata=None,
        catalog=None,
        simulate=True,
    )
    assert report["simulation"]["status"] == "skipped"
    assert "no jig" in report["simulation"]["reason"]
