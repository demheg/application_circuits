"""Run a WE component model inside a shipped LTspice application circuit.

Two substitution modes, both leaving the shipped circuit otherwise untouched:

- **instance** (2-terminal parts): the slot instance keeps its symbol and
  position; only its electrical binding changes (``Prefix`` -> ``X``,
  ``Value`` -> WE model name, plus ``.inc`` of the model library).
- **pair** (4-terminal magnetics): a pair of coupled inductors and their ``K``
  statement is replaced by one 4-pin subcircuit. LTspice couples inductors
  with the dot at the first node; WE 4-pin magnetics use pins 1-2 (winding 1)
  and 3-4 (winding 2) with dots at 1 and 4, so the netlist line is
  ``Xdut L1+ L1- L2- L2+ <subckt>``. The edit happens in the netlist generated
  from the shipped schematic.

Each part is simulated twice: the unmodified circuit (baseline) and the
circuit with the WE model (substituted). The probe net's waveform is compared
between the two runs. LTspice is driven as ``-netlist`` then ``-b`` because
``-b`` directly on an .asc hangs under Wine.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .config import CIRCUITS_DIR, LTSPICE_EXE, WE_SUB_DIR, wine_path

LOG_POINTS = 7


class SimulationError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# LTspice invocation -- read this when moving to Windows.
#
# This code was developed on Linux, where LTspice (a Windows program) runs
# under Wine, so every invocation is prefixed with "wine" and paths are passed
# as Wine Z:-drive paths (see config.wine_path). On a Windows machine with
# LTspice installed natively:
#   1. set WMT_LTSPICE_EXE to the installed XVIIx64.exe (the default already
#      points at C:/Program Files/LTC/LTspiceXVII/XVIIx64.exe on win32), and
#   2. _ltspice_cmd() below then drops the "wine" prefix automatically and
#      _host_path() passes plain Windows paths.
# The two-step "-netlist" then "-b" execution is intentional and should be
# kept: it is deterministic, and "-b" directly on an .asc hangs under Wine.


def _ltspice_cmd(*args: str) -> list[str]:
    import sys

    prefix = [] if sys.platform == "win32" else ["wine"]
    return [*prefix, str(LTSPICE_EXE), *args]


def _host_path(path: Path) -> str:
    import sys

    return str(path.resolve()) if sys.platform == "win32" else wine_path(path)


def _require_ltspice() -> None:
    if not LTSPICE_EXE.exists():
        raise SimulationError(f"LTspice executable not found: {LTSPICE_EXE}")


# ---------------------------------------------------------------------------
# substitution


_INSTNAME_RE = re.compile(r"^SYMATTR\s+InstName\s+(\S+)", re.IGNORECASE)


def substitute_instance(asc_text: str, slot: str, subckt: str, lib_name: str) -> str:
    """Return *asc_text* with instance *slot* bound to the WE model *subckt*."""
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


def substitute_pair_netlist(
    net_text: str, slots: tuple[str, str], subckt: str, lib_name: str
) -> str:
    """Replace two coupled inductors + their K statement by one 4-pin subckt."""
    found: dict[str, tuple[str, str]] = {}
    out: list[str] = []
    for line in net_text.splitlines():
        tokens = line.split()
        if not tokens:
            continue
        name = tokens[0]
        upper = name.upper()
        if upper in (slots[0].upper(), slots[1].upper()) and upper.startswith("L"):
            if len(tokens) < 4:
                raise SimulationError(f"cannot parse inductor line: {line!r}")
            found[upper] = (tokens[1], tokens[2])
            continue  # drop the inductor line
        if upper.startswith("K") and any(
            s.upper() in [t.upper() for t in tokens[1:]] for s in slots
        ):
            continue  # drop coupling statements referencing the pair
        out.append(line)
    missing = [s for s in slots if s.upper() not in found]
    if missing:
        raise SimulationError(f"pair slots not found in netlist: {missing}")
    (l1p, l1n), (l2p, l2n) = found[slots[0].upper()], found[slots[1].upper()]
    # WE 4-pin magnetics: pins 1-2 winding 1, 3-4 winding 2, dots at 1 and 4.
    out.append(f"Xdut {l1p} {l1n} {l2n} {l2p} {subckt}")
    out.append(f'.inc "{lib_name}"')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# execution


def _netlist(asc_path: Path) -> Path:
    try:
        proc = subprocess.run(
            _ltspice_cmd("-netlist", _host_path(asc_path)),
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
    return net_path


def _run_net(net_path: Path) -> Path:
    try:
        proc = subprocess.run(
            _ltspice_cmd("-b", _host_path(net_path)),
            capture_output=True,
            text=True,
            timeout=600,
        )
    except subprocess.TimeoutExpired as exc:
        raise SimulationError(f"LTspice simulation timed out for {net_path.name}") from exc
    raw_path = net_path.with_suffix(".raw")
    if not raw_path.exists():
        raise SimulationError(
            f"LTspice produced no output for {net_path.name}: "
            f"exit={proc.returncode} stderr={proc.stderr[-500:]!r}"
        )
    return raw_path


# ---------------------------------------------------------------------------
# result extraction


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


def _probe_trace(probe: str) -> str:
    """Probe may be a bare net name (-> V(net)) or an explicit trace (I(R1))."""
    return probe if re.match(r"^[vi]\(", probe, re.IGNORECASE) else f"V({probe})"


def _ac_summary(raw_path: Path, probe: str) -> dict[str, Any]:
    from PyLTSpice import RawRead

    raw = RawRead(str(raw_path))
    freqs = [f.real for f in _get_trace(raw, "frequency")]
    mags = [abs(v) for v in _get_trace(raw, _probe_trace(probe))]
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
    values = [v.real for v in _get_trace(raw, _probe_trace(probe))]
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


# ---------------------------------------------------------------------------
# top level


def run_in_application(
    subckt: str,
    lib_file: str,
    application: dict[str, Any],
    work_dir: Path | None = None,
) -> dict[str, Any]:
    """Run baseline + WE-model-substituted simulation of one application circuit."""
    circuit_rel = str(application["circuit"])
    probe = str(application["probe"])
    slots: tuple[str, ...] = tuple(str(s) for s in application["slots"])
    if len(slots) not in (1, 2):
        raise SimulationError(f"unsupported slot count: {len(slots)}")
    src = CIRCUITS_DIR / circuit_rel
    if not src.exists():
        raise SimulationError(f"application circuit not found: {src}")
    lib_src = WE_SUB_DIR / lib_file
    if not lib_src.exists():
        raise SimulationError(f"model library not found: {lib_src}")

    asc_text = src.read_text(encoding="cp1252", errors="replace")

    def _run(directory: Path) -> dict[str, Any]:
        shutil.copy(lib_src, directory / lib_src.name)
        baseline = directory / "baseline.asc"
        baseline.write_text(asc_text, encoding="cp1252", newline="")
        if len(slots) == 1:
            modified = substitute_instance(asc_text, slots[0], subckt, lib_src.name)
            dut = directory / "dut.asc"
            dut.write_text(modified, encoding="cp1252", newline="")
            raw_dut = _run_net(_netlist(dut))
        else:
            baseline_net = _netlist(baseline)
            modified_net = substitute_pair_netlist(
                baseline_net.read_text(encoding="cp1252", errors="replace"),
                (slots[0], slots[1]),
                subckt,
                lib_src.name,
            )
            dut_net = directory / "dut.net"
            dut_net.write_text(modified_net, encoding="cp1252", newline="")
            raw_dut = _run_net(dut_net)
        raw_base = _run_net(_netlist(baseline) if len(slots) == 1 else baseline_net)
        analysis, base_summary = _summarize(raw_base, probe)
        analysis_dut, dut_summary = _summarize(raw_dut, probe)
        if analysis_dut != analysis:
            raise SimulationError(f"analysis mismatch: baseline {analysis}, dut {analysis_dut}")
        return {
            "status": "ok",
            "circuit": circuit_rel,
            "slots": list(slots),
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
