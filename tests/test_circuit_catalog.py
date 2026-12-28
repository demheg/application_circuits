"""Tests for the shipped-circuits catalog parser."""

from __future__ import annotations

import pytest

from we_model_tester.circuit_catalog import _parse_asc, build_catalog, categorize
from we_model_tester.config import LTSPICE_EXAMPLES_DIR

ASC_SAMPLE = """\
Version 4
SHEET 1 1544 680
WIRE 80 -64 80 -96
SYMBOL voltage 80 48 R0
SYMATTR InstName V1
SYMATTR Value 24
SYMBOL cap 200 48 R0
SYMATTR InstName C1
TEXT 144 144 Left 2 !.ac dec 100 1 1G
TEXT 24 -256 Left 4 ;EMI filter test bench
"""


def test_parse_asc_extracts_symbols_directives_sources(tmp_path):
    asc = tmp_path / "sample.asc"
    asc.write_text(ASC_SAMPLE)
    parsed = _parse_asc(asc)
    assert parsed["symbols"] == ["cap", "voltage"]
    assert parsed["analyses"] == ["ac"]
    assert parsed["directives"] == [".ac dec 100 1 1G"]
    assert parsed["sources"] == ["24"]
    assert "EMI filter test bench" in parsed["description"]


def test_categorize_keyword_rules():
    parsed = {"symbols": [], "description": ""}
    assert categorize("ISO7637-2_example", parsed, {}) == "emc_immunity"
    assert categorize("colpits", parsed, {}) == "oscillator"
    assert categorize("butter", parsed, {}) == "filter"
    assert categorize("totally_unknown_name", parsed, {}) == "misc"


def test_categorize_override_wins():
    parsed = {"symbols": [], "description": ""}
    assert categorize("butter", parsed, {"butter": "emc_immunity"}) == "emc_immunity"


@pytest.mark.skipif(not LTSPICE_EXAMPLES_DIR.exists(), reason="LTspice not installed")
def test_catalog_covers_shipped_examples():
    catalog = build_catalog()
    assert "Educational/ISO7637-2_example.asc" in catalog
    entry = catalog["Educational/ISO7637-2_example.asc"]
    assert entry["category"] == "emc_immunity"
    assert "tran" in entry["analyses"]
    # jigs are tagged as product demos
    jigs = [e for e in catalog.values() if e["group"] == "jigs"]
    assert jigs and all(e["category"] == "product_demo" for e in jigs)
