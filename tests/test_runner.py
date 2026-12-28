"""Unit tests for jig generation and metric computation (no LTspice needed),
plus an end-to-end smoke test that runs a real model through Wine LTspice."""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import pytest

from we_model_tester.config import LTSPICE_EXE, WE_SUB_DIR
from we_model_tester.runner import (
    build_netlist,
    impedance_metrics,
    run_ac_impedance,
)


def test_build_netlist_mentions_dut_and_ac(tmp_path):
    lib = tmp_path / "model.lib"
    netlist = build_netlist("0402_885012005083_2.2pF", lib)
    assert "Xdut in 0 0402_885012005083_2.2pF" in netlist
    assert ".ac dec 50 100 1e+09" in netlist
    assert "Z:" in netlist  # wine path


def test_impedance_metrics_rc_circuit():
    # synthetic |Z| curve: 1 kOhm flat with a dip at 1 MHz
    freqs = [10**i for i in range(3, 10)]
    mags = [1e3, 1e3, 1e2, 1e3, 1e3, 1e3, 1e3]
    metrics = impedance_metrics(freqs, mags)
    assert metrics["z_min_ohm"] == 1e2
    assert metrics["f_at_z_min_hz"] == 1e6
    assert metrics["z_max_ohm"] == 1e3
    assert metrics["n_points"] == 7
    z_1m = metrics["z_at_reference_freqs_ohm"]["1000000"]
    assert math.isclose(z_1m, 1e2)


@pytest.mark.e2e
@pytest.mark.skipif(
    not LTSPICE_EXE.exists() or shutil.which("wine") is None,
    reason="LTspice under Wine not available",
)
def test_e2e_mlcc_impedance_sweep(tmp_path):
    """Run a known MLCC model through the ac_impedance jig in real LTspice."""
    lib_files = sorted(WE_SUB_DIR.glob("WCAP-CSGP_*.lib"))
    if not lib_files:
        pytest.skip("WE MLCC library not present")
    lib_file = lib_files[0].name
    subckt = None
    for line in (WE_SUB_DIR / lib_file).read_text(errors="replace").splitlines():
        if line.lower().startswith(".subckt"):
            subckt = line.split()[1]
            break
    assert subckt, f"no subckt found in {lib_file}"

    metrics = run_ac_impedance(subckt, lib_file, work_dir=tmp_path)
    assert metrics["status"] == "ok"
    assert metrics["n_points"] > 100
    # a capacitor's |Z| falls with frequency up to its self-resonant point
    assert metrics["f_at_z_min_hz"] > 1e5
    assert metrics["z_at_reference_freqs_ohm"]["1000000"] > 0
