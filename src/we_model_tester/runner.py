"""Run a WE component model inside a shipped LTspice application circuit.

The device under test replaces an existing component instance of the schematic
(``.asc``): the instance keeps its symbol and position, only its electrical
binding changes (``Prefix`` -> ``X`` subcircuit, ``Value`` -> WE model name,
plus an ``.inc`` of the model library). This works for 2-terminal parts and
leaves the schematic wiring untouched.

Each part is simulated twice: the unmodified circuit (baseline) and the
circuit with the WE model (substituted). The probe net's waveform is compared
between the two runs.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import LTSPICE_EXAMPLES_DIR, LTSPICE_EXE, WE_SUB_DIR, wine_path

LOG_POINTS = 7


class SimulationError(RuntimeError):
    pass


def _require_ltspice() -> None:
    if not LTSPICE_EXE.exists():
        raise SimulationError(f"LTspice executable not found: {LTSPICE_EXE}")


_INSTNAME_RE = re.compile(r"^SYMATTR\s+InstName\s+(\S+)", re.IGNORECASE)


def substitute_instance(asc_text: str, slot: str, subckt: str, lib_name: str) -> str:
    """Return *asc_text* with instance *slot* bound to the WE model *subckt*.

    The instance's symbol and geometry are preserved; only the electrical
    binding changes. The model library is referenced with a relative ``.inc``
    (the .lib file is copied next to the schematic before running).
    """
    term = "\r\n" if "\r\n" in asc_text else "\n"
    lines = asc_text.splitlines(keepends=True)
    out: list[str] = []
    replaced = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.upper().startswith("SYMBOL "):
            out.append(line)
            i += 1
            continue
        block = [line]
        j = i + 1
        while j < len(lines) and lines[j].upper().startswith(("WINDOW ", "SYMATTR ")):
            block.append(lines[j])
            j += 1
        i = j
        instname = next((m.group(1) for b in block if (m := _INSTNAME_RE.match(b.strip()))), None)
        if instname is None or instname.casefold() != slot.casefold():
            out.extend(block)
            continue
        new_block: list[str] = []
        has_value = False
        for b in block:
            stripped = b.strip()
            upper = stripped.upper()
            if not upper.startswith("SYMATTR "):
                new_block.append(b)
                continue
            key = stripped.split(None, 2)[1].lower()
            eol = "\r\n" if b.endswith("\r\n") else "\n"
            if key == "value":
                new_block.append(f"SYMATTR Value {subckt}{eol}")
                has_value = True
            elif key in ("prefix", "value2", "spiceline"):
                continue  # replaced by Prefix X / dropped
            else:
                new_block.append(b)
        if not has_value:
            new_block.append(f"SYMATTR Value {subckt}{term}")
        new_block.append(f"SYMATTR Prefix X{term}")
        out.extend(new_block)
        replaced = True
    if not replaced:
        raise SimulationError(f"slot instance {slot!r} not found in schematic")
    out.append(f'TEXT 0 0 Left 2 !.inc "{lib_name}"{term}')
    return "".join(out)


def _execute(asc_path: Path) -> Path:
    """Run LTspice on an .asc and return the .raw output path.

    Two invocations: ``-netlist`` converts the schematic to a netlist, then
    ``-b`` runs it. (``-b`` directly on an .asc hangs under Wine because the
    schematic editor never returns to the batch loop.)
    """
    _require_ltspice()
    try:
        proc = subprocess.run(
            ["wine", str(LTSPICE_EXE), "-netlist", wine_path(asc_path)],
            capture_output=True,
            text=True,
            timeout=180,
        )
    except subprocess.TimeoutExpired as exc:
        raise SimulationError(f"LTspice netlisting timed out for {asc_path.name}") from exc
    net_path = asc_path.with_suffix(".net")
    if not net_path.exists():
        raise SimulationError(
            f"LTspice netlisting failed for {asc_path.name}: "
            f"exit={proc.returncode} stderr={proc.stderr[-500:]!r}"
        )
    try:
        proc = subprocess.run(
            ["wine", str(LTSPICE_EXE), "-b", wine_path(net_path)],
            capture_output=True,
            text=True,
            timeout=600,
        )
    except subprocess.TimeoutExpired as exc:
        raise SimulationError(f"LTspice simulation timed out for {asc_path.name}") from exc
    raw_path = asc_path.with_suffix(".raw")
    if not raw_path.exists():
        raise SimulationError(
            f"LTspice produced no output for {asc_path.name}: "
            f"exit={proc.returncode} stderr={proc.stderr[-500:]!r}"
        )
    return raw_path


def _get_trace(raw: Any, name: str) -> list[complex]:
    names = {t.casefold(): t for t in raw.get_trace_names()}
    if name.casefold() not in names:
        raise SimulationError(
            f"trace {name!r} not in simulation output (have: {sorted(names)[:20]})"
        )
    return [complex(v) for v in raw.get_trace(names[name.casefold()]).get_wave()]


def _interp_log(xs: list[float], ys: list[float], target: float) -> float | None:
    if not xs or target < xs[0] or target > xs[-1]:
        return None
    for lo in range(len(xs) - 1):
        if xs[lo] <= target <= xs[lo + 1]:
            x0, x1, y0, y1 = xs[lo], xs[lo + 1], ys[lo], ys[lo + 1]
            if x1 <= x0 or y0 <= 0 or y1 <= 0:
                return y0
            t = math.log10(target / x0) / math.log10(x1 / x0)
            return 10 ** (math.log10(y0) + t * (math.log10(y1) - math.log10(y0)))
    return None


def _ac_summary(raw_path: Path, probe: str) -> dict[str, Any]:
    from PyLTSpice import RawRead

    raw = RawRead(str(raw_path))
    freqs = [f.real for f in _get_trace(raw, "frequency")]
    mags = [abs(v) for v in _get_trace(raw, f"V({probe})")]
    fmin, fmax = min(freqs), max(freqs)
    lo, hi = math.log10(fmin), math.log10(fmax)
    targets = [10 ** (lo + (hi - lo) * k / (LOG_POINTS - 1)) for k in range(LOG_POINTS)]
    idx_peak = max(range(len(mags)), key=mags.__getitem__)
    return {
        "probe": probe,
        "f_min_hz": fmin,
        "f_max_hz": fmax,
        "n_points": len(freqs),
        "probe_mag_at_freqs": {f"{t:.6g}": _interp_log(freqs, mags, t) for t in targets},
        "probe_peak_mag": mags[idx_peak],
        "probe_peak_freq_hz": freqs[idx_peak],
    }


def _tran_summary(raw_path: Path, probe: str) -> dict[str, Any]:
    from PyLTSpice import RawRead

    raw = RawRead(str(raw_path))
    times = [t.real for t in _get_trace(raw, "time")]
    values = [v.real for v in _get_trace(raw, f"V({probe})")]
    half = len(times) // 2
    tail = values[half:]
    mean = sum(tail) / len(tail)
    rms = math.sqrt(sum(v * v for v in tail) / len(tail))
    return {
        "probe": probe,
        "t_stop_s": max(times),
        "n_points": len(times),
        "probe_mean_v": mean,
        "probe_rms_v": rms,
        "probe_vpp": max(tail) - min(tail),
    }


def _summarize(raw_path: Path, probe: str) -> tuple[str, dict[str, Any]]:
    from PyLTSpice import RawRead

    names = [t.casefold() for t in RawRead(str(raw_path)).get_trace_names()]
    if "frequency" in names:
        return "ac", _ac_summary(raw_path, probe)
    return "tran", _tran_summary(raw_path, probe)


def _delta(analysis: str, base: dict[str, Any], dut: dict[str, Any]) -> dict[str, Any]:
    if analysis == "ac":
        out: dict[str, Any] = {}
        for f, m_dut in dut["probe_mag_at_freqs"].items():
            m_base = base["probe_mag_at_freqs"].get(f)
            out[f] = 20 * math.log10(m_dut / m_base) if m_dut and m_base and m_base > 0 else None
        return {"probe_mag_delta_db_at_freqs": out}
    return {
        "probe_vpp_ratio": (dut["probe_vpp"] / base["probe_vpp"] if base["probe_vpp"] else None),
        "probe_mean_delta_v": dut["probe_mean_v"] - base["probe_mean_v"],
    }


def run_in_application(
    subckt: str,
    lib_file: str,
    application: dict[str, Any],
    work_dir: Path | None = None,
) -> dict[str, Any]:
    """Run baseline + WE-model-substituted simulation of one application circuit."""
    circuit_rel = str(application["circuit"])
    slot = str(application["slot"])
    probe = str(application["probe"])
    src = LTSPICE_EXAMPLES_DIR / circuit_rel
    if not src.exists():
        raise SimulationError(f"application circuit not found: {src}")
    lib_src = WE_SUB_DIR / lib_file
    if not lib_src.exists():
        raise SimulationError(f"model library not found: {lib_src}")

    asc_text = src.read_text(encoding="cp1252", errors="replace")
    modified = substitute_instance(asc_text, slot, subckt, lib_src.name)

    def _run(directory: Path) -> dict[str, Any]:
        shutil.copy(lib_src, directory / lib_src.name)
        baseline = directory / "baseline.asc"
        baseline.write_text(asc_text, encoding="cp1252", newline="")
        dut = directory / "dut.asc"
        dut.write_text(modified, encoding="cp1252", newline="")
        raw_base = _execute(baseline)
        raw_dut = _execute(dut)
        analysis, base_summary = _summarize(raw_base, probe)
        analysis_dut, dut_summary = _summarize(raw_dut, probe)
        if analysis_dut != analysis:
            raise SimulationError(f"analysis mismatch: baseline {analysis}, dut {analysis_dut}")
        return {
            "status": "ok",
            "circuit": circuit_rel,
            "slot": slot,
            "probe": probe,
            "note": application.get("note"),
            "analysis": analysis,
            "baseline": base_summary,
            "substituted": dut_summary,
            "delta": _delta(analysis, base_summary, dut_summary),
        }

    if work_dir is not None:
        work_dir.mkdir(parents=True, exist_ok=True)
        return _run(work_dir)
    with tempfile.TemporaryDirectory(prefix="wmt_") as tmp:
        return _run(Path(tmp))
