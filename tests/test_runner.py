"""Unit tests for .asc substitution (no LTspice needed),
plus an end-to-end smoke test that runs a real circuit through Wine LTspice."""

from __future__ import annotations

import shutil

import pytest

from we_model_tester.config import LTSPICE_EXE
from we_model_tester.runner import run_in_application, substitute_instance

ASC_SAMPLE = (
    "Version 4\r\n"
    "SHEET 1 1544 680\r\n"
    "WIRE 80 -64 80 -96\r\n"
    "SYMBOL cap 2080 -416 R0\r\n"
    "SYMATTR InstName C1\r\n"
    "SYMATTR Value {C}\r\n"
    "SYMBOL voltage 80 48 R0\r\n"
    "WINDOW 123 0 0 Left 0\r\n"
    "SYMATTR InstName V1\r\n"
    "SYMATTR Value 24\r\n"
    "TEXT 144 144 Left 2 !.ac oct 500 100 10k\r\n"
)


def test_substitute_replaces_binding_only():
    out = substitute_instance(ASC_SAMPLE, "C1", "0402_885012005083_2.2pF", "WCAP-CSGP.lib")
    assert "SYMBOL cap 2080 -416 R0" in out  # symbol and geometry untouched
    assert "SYMATTR InstName C1" in out
    assert "SYMATTR Value 0402_885012005083_2.2pF\r\n" in out
    assert "{C}" not in out
    assert "SYMATTR Prefix X\r\n" in out
    assert '.inc "WCAP-CSGP.lib"' in out
    # other instances untouched
    assert "SYMATTR Value 24" in out
    assert out.count("SYMATTR Prefix X") == 1


def test_substitute_keeps_other_symattrs():
    asc = ASC_SAMPLE.replace(
        "SYMATTR Value {C}\r\n", "SYMATTR Value {C}\r\nSYMATTR SpiceLine Rser=.1\r\n"
    )
    out = substitute_instance(asc, "C1", "sub_x", "x.lib")
    assert "SpiceLine" not in out


def test_substitute_unknown_slot_raises():
    from we_model_tester.runner import SimulationError

    with pytest.raises(SimulationError):
        substitute_instance(ASC_SAMPLE, "C99", "sub_x", "x.lib")


NET_SAMPLE = """\
* Z:\\home\\example\\trafo.asc
V1 IN 0 PULSE(0 1 0 10n 10n 5u 10u)
L1 N001 0 100µ
L2 OUT 0 900µ
R1 OUT N001 10
K1 L1 L2 1
.tran 100u
.backanno
.end
"""


def test_substitute_pair_netlist():
    from we_model_tester.runner import substitute_pair_netlist

    out = substitute_pair_netlist(NET_SAMPLE, ("L1", "L2"), "9260_744220_4.7m", "WE-SL2.lib")
    assert "Xdut N001 0 0 OUT 9260_744220_4.7m" in out
    assert '.inc "WE-SL2.lib"' in out
    assert not any(line.startswith(("L1 ", "L2 ", "K1 ")) for line in out.splitlines())
    assert "V1 IN 0 PULSE" in out  # rest of circuit untouched


def test_substitute_pair_missing_slot_raises():
    from we_model_tester.runner import SimulationError, substitute_pair_netlist

    with pytest.raises(SimulationError):
        substitute_pair_netlist(NET_SAMPLE, ("L1", "L9"), "sub", "x.lib")


@pytest.mark.e2e
@pytest.mark.skipif(
    not LTSPICE_EXE.exists() or shutil.which("wine") is None,
    reason="LTspice under Wine not available",
)
def test_e2e_mlcc_in_passive_filter(tmp_path):
    """Substitute a real WE MLCC into the shipped passive.asc ladder filter."""
    from we_model_tester.inventory import build_inventory

    entry = build_inventory().get("885012006001")
    if entry is None:
        pytest.skip("WE MLCC library not present")
    application = {
        "circuit": "tc01_lc_ladder_lowpass.asc",
        "slots": ["C1"],
        "probe": "OUT",
    }
    result = run_in_application(
        subckt=str(entry["subckt"]),
        lib_file=str(entry["lib_file"]),
        application=application,
        work_dir=tmp_path,
    )
    assert result["status"] == "ok"
    assert result["analysis"] == "ac"
    assert result["baseline"]["n_points"] > 100
    sub = result["substituted"]["probe_mag_at_freqs"]
    assert any(v is not None and v > 0 for v in sub.values())
    assert (tmp_path / "dut.asc").exists()
    assert (tmp_path / "dut.raw").exists()


@pytest.mark.e2e
@pytest.mark.skipif(
    not LTSPICE_EXE.exists() or shutil.which("wine") is None,
    reason="LTspice under Wine not available",
)
def test_e2e_cmc_in_transformer_circuit(tmp_path):
    """Substitute a real WE common-mode choke into Transformer.asc (coupled pair)."""
    from we_model_tester.inventory import build_inventory

    entry = build_inventory().get("744212100")  # WE-SL1 CMC, 4 nodes
    if entry is None:
        pytest.skip("WE-SL1 library not present")
    application = {
        "circuit": "tc04_coupled_inductor_pair.asc",
        "slots": ["L1", "L2"],
        "probe": "I(R1)",
    }
    result = run_in_application(
        subckt=str(entry["subckt"]),
        lib_file=str(entry["lib_file"]),
        application=application,
        work_dir=tmp_path,
    )
    assert result["status"] == "ok"
    assert result["analysis"] == "tran"
    assert result["substituted"]["n_points"] > 10
    assert (tmp_path / "dut.net").exists()
