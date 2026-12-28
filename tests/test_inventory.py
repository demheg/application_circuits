"""Tests for the WE .lib inventory parser."""

from __future__ import annotations

from we_model_tester.inventory import parse_lib

LIB_SAMPLE = """\
**************************************************
* Manufacturer:           Wurth Elektronik
* Kinds:                  MLCCs - Multilayer Ceramic Chip Capacitors
* Matchcode:              WCAP-CSGP_100V
* Version:                rev26a
**************************************************
.subckt 0402_885012005083_2.2pF 1 2
Rser 1 3 0.644
Lser 2 4 0.00000000032
C1 3 4 0.0000000000022
Rpar 3 4 10000000000
.ends 0402_885012005083_2.2pF
*******
.subckt 0603_885012006001_1nF 1 2
C1 1 2 1e-9
.ends 0603_885012006001_1nF
"""


def test_parse_lib_header_and_subckts(tmp_path):
    lib = tmp_path / "WCAP-CSGP_test.lib"
    lib.write_text(LIB_SAMPLE)
    parsed = parse_lib(lib)
    assert parsed.kinds == "MLCCs - Multilayer Ceramic Chip Capacitors"
    assert parsed.matchcode == "WCAP-CSGP_100V"
    assert parsed.encrypted is False
    assert len(parsed.subckts) == 2
    first = parsed.subckts[0]
    assert first.articles == ["885012005083"]
    assert first.node_count == 2
    assert first.element_kinds == {"C": 1, "L": 1, "R": 2}
    assert first.has_coupling is False


def test_parse_lib_encrypted(tmp_path):
    lib = tmp_path / "encrypted.lib"
    lib.write_text("* LTspice Encrypted File\n* Kinds: Variable Step Down LGA Module\n")
    parsed = parse_lib(lib)
    assert parsed.encrypted is True
    assert parsed.kinds == "Variable Step Down LGA Module"
    assert parsed.subckts == []
