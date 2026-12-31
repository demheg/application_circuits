"""Tests for the shipped-circuits catalog."""

from __future__ import annotations

from we_model_tester.catalog import build_catalog, parse_asc
from we_model_tester.config import CIRCUITS_DIR

ASC_SAMPLE = """\
Version 4
SHEET 1 1544 680
SYMBOL ind 1552 1136 R270
WINDOW 0 32 56 VTop 2
WINDOW 3 5 56 VBottom 2
SYMATTR InstName L1
SYMATTR Value 150u
SYMBOL cap 200 48 R0
SYMATTR InstName C1
SYMATTR Value 10n
TEXT 144 144 Left 2 !.ac dec 100 1 1G
"""


def test_parse_asc_extracts_slots_and_analyses(tmp_path):
    asc = tmp_path / "sample.asc"
    asc.write_text(ASC_SAMPLE)
    parsed = parse_asc(asc)
    assert parsed["analyses"] == ["ac"]
    assert parsed["passive_slots"] == {
        "L1": {"symbol": "ind", "value": "150u", "value_si": 150e-6},
        "C1": {"symbol": "cap", "value": "10n", "value_si": 10e-9},
    }


def test_build_catalog_covers_shipped_circuits():
    catalog = build_catalog()
    assert len(catalog) == 17
    for name, entry in catalog.items():
        assert entry["passive_slots"], f"{name} has no substitutable slot"
    assert catalog["tc04_coupled_inductor_pair.asc"]["passive_slots"]["L1"]["symbol"] == "ind"
    assert "led" in {
        s["symbol"] for s in catalog["tc16_boost_led_driver.asc"]["passive_slots"].values()
    }


def test_circuits_dir_has_only_cataloged_asc():
    on_disk = {p.name for p in CIRCUITS_DIR.glob("*.asc")}
    assert on_disk == set(build_catalog())
