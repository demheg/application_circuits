"""Run a component model in an LTspice test jig (headless, via Wine batch mode).

The available jig is ``ac_impedance``: a 1 A AC current excitation across the
device under test, swept in frequency, so |V| across the part equals |Z| in
ohms. The jig is emitted as a plain SPICE netlist (LTspice runs ``.net``
files directly with ``-b``), which keeps generation deterministic.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import LTSPICE_EXE, WE_SUB_DIR, wine_path

FSTART_HZ = 100.0
FSTOP_HZ = 1e9
POINTS_PER_DECADE = 50
REFERENCE_FREQS_HZ = [1e6, 10e6, 100e6]

NETLIST_TEMPLATE = """\
* we-model-tester ac_impedance jig
* DUT: {subckt} from {lib_file}
.inc "{lib_path}"
I1 in 0 AC 1
Xdut in 0 {subckt}
.ac dec {points_per_decade} {fstart} {fstop}
.end
"""


class SimulationError(RuntimeError):
    pass


def _require_ltspice() -> None:
    if not LTSPICE_EXE.exists():
        raise SimulationError(f"LTspice executable not found: {LTSPICE_EXE}")


def build_netlist(subckt: str, lib_file: Path) -> str:
    return NETLIST_TEMPLATE.format(
        subckt=subckt,
        lib_file=lib_file.name,
        lib_path=wine_path(lib_file),
        points_per_decade=POINTS_PER_DECADE,
        fstart=f"{FSTART_HZ:g}",
        fstop=f"{FSTOP_HZ:g}",
    )


def _execute(netlist_path: Path) -> Path:
    """Run LTspice in batch mode and return the path of the .raw output."""
    _require_ltspice()
    proc = subprocess.run(
        ["wine", str(LTSPICE_EXE), "-b", wine_path(netlist_path)],
        capture_output=True,
        text=True,
        timeout=600,
    )
    raw_path = netlist_path.with_suffix(".raw")
    if not raw_path.exists():
        raise SimulationError(
            f"LTspice produced no output for {netlist_path.name}: "
            f"exit={proc.returncode} stderr={proc.stderr[-500:]!r}"
        )
    return raw_path


def _read_ac(raw_path: Path) -> tuple[list[float], list[float]]:
    from PyLTSpice import RawRead  # imported lazily: heavy dependency

    raw = RawRead(str(raw_path))
    freq = raw.get_trace("frequency").get_wave()
    voltage = raw.get_trace("V(in)").get_wave()
    # PyLTSpice 6 returns complex arrays; the frequency axis is real-valued.
    return [float(complex(f).real) for f in freq], [abs(complex(v)) for v in voltage]


def _interp_mag(freqs: list[float], mags: list[float], target: float) -> float | None:
    """Log-log interpolation of |Z| at *target* Hz."""
    if target < freqs[0] or target > freqs[-1]:
        return None
    for lo, hi in zip(range(len(freqs) - 1), range(1, len(freqs)), strict=True):
        if freqs[lo] <= target <= freqs[hi]:
            f0, f1 = freqs[lo], freqs[hi]
            z0, z1 = mags[lo], mags[hi]
            if f0 == f1 or z0 <= 0 or z1 <= 0:
                return z0
            t = math.log10(target / f0) / math.log10(f1 / f0)
            return 10 ** (math.log10(z0) + t * (math.log10(z1) - math.log10(z0)))
    return None


def impedance_metrics(freqs: list[float], mags: list[float]) -> dict[str, Any]:
    idx_min = min(range(len(mags)), key=mags.__getitem__)
    idx_max = max(range(len(mags)), key=mags.__getitem__)
    return {
        "f_start_hz": FSTART_HZ,
        "f_stop_hz": FSTOP_HZ,
        "n_points": len(freqs),
        "z_min_ohm": mags[idx_min],
        "f_at_z_min_hz": freqs[idx_min],
        "z_max_ohm": mags[idx_max],
        "f_at_z_max_hz": freqs[idx_max],
        "z_at_reference_freqs_ohm": {
            str(int(f)): _interp_mag(freqs, mags, f) for f in REFERENCE_FREQS_HZ
        },
    }


def run_ac_impedance(
    subckt: str,
    lib_file: str,
    work_dir: Path | None = None,
) -> dict[str, Any]:
    """Simulate one 2-terminal model and return impedance metrics."""
    lib_path = WE_SUB_DIR / lib_file
    if not lib_path.exists():
        raise SimulationError(f"model library not found: {lib_path}")
    netlist = build_netlist(subckt, lib_path)

    def _run(directory: Path) -> dict[str, Any]:
        netlist_path = directory / "dut_ac_impedance.net"
        netlist_path.write_text(netlist)
        raw_path = _execute(netlist_path)
        freqs, mags = _read_ac(raw_path)
        metrics = impedance_metrics(freqs, mags)
        metrics["jig"] = "ac_impedance"
        metrics["status"] = "ok"
        return metrics

    if work_dir is not None:
        work_dir.mkdir(parents=True, exist_ok=True)
        return _run(work_dir)
    with tempfile.TemporaryDirectory(prefix="wmt_") as tmp:
        return _run(Path(tmp))
