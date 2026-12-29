"""Build a categorized JSON database of the application circuits shipped with LTspice.

Scans ``examples/Educational`` and ``examples/jigs`` inside the LTspice
installation, parses each ``.asc`` schematic (symbols, SPICE directives,
comment text) and assigns an application category plus operating conditions.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from .config import CIRCUIT_CATALOG_JSON, CIRCUIT_OVERRIDES, LTSPICE_EXAMPLES_DIR
from .values import parse_ltspice_value

# Schematic symbols whose instances a WE model can replace. "ind2" (dotted
# inductor) is normalized to "ind" for slot-kind matching.
SLOT_SYMBOLS = {
    "cap",
    "ind",
    "ind2",
    "res",
    "ferrite",
    "diode",
    "led",
    "varactor",
    "specialfunctions\\\\varistor",  # .asc stores the path with doubled backslash
}
SLOT_SYMBOL_NORMALIZE = {"ind2": "ind", "specialfunctions\\\\varistor": "varistor"}

SYMBOL_RE = re.compile(r"^SYMBOL\s+(\S+)", re.IGNORECASE)
TEXT_RE = re.compile(r"^TEXT\s+\S+\s+\S+\s+\S+\s+\S+\s+(.*)$", re.IGNORECASE)
SYMATTR_RE = re.compile(r"^SYMATTR\s+(\S+)\s+(.*)$", re.IGNORECASE)
ANALYSIS_RE = re.compile(r"^\.(tran|ac|dc|op|noise|tf|step|meas|four|temp)\b", re.IGNORECASE)
SOURCE_VALUE_RE = re.compile(
    r"(SINE|PULSE|EXP|PWL)\s*\(([^)]*)\)|^([\d.]+(?:e[+-]?\d+)?\s*(?:meg|k|m|u|n|p|f)?)\b",
    re.IGNORECASE,
)

# (category, regex against "<filename> <symbols> <comment text>")
CATEGORY_RULES: list[tuple[str, str]] = [
    ("emc_immunity", r"iso\s?7637|iso\s?16750|load.?dump"),
    ("filter", r"butter|notch|cohn|linkwitz|\bfc\b|crossover"),
    (
        "oscillator",
        r"colpits|hartl|pierce|clapp|wien|phase.?shift|relax|astable|mc1648|ne555|oscillator|varactor",
    ),
    (
        "measurement_technique",
        r"loopgain|gft|\bfra\b|measurebw|middlebrook|s-param|transmissionline",
    ),
    (
        "characterization",
        r"curvetrace|stepmodel|steptemp|stepac|stepnoise|montecarlo|dcoppnt|bandgaps",
    ),
    ("noise", r"noisefigure|\bnoise\b"),
    ("power_conversion", r"royer|dimmer|vswitch|forward|flyback|buck|boost"),
    ("transformer_demo", r"transformer"),
    ("waveform_io", r"wavein|waveout"),
    (
        "signal_chain",
        r"opamp|phono|audio|logamp|howland|electrometer|preamp|lm\d|sampleandhold|twotau|halfslope|p2|100w|1563|\b160\b",
    ),
    ("passive_demo", r"passive|varistor"),
]

SOURCE_SYMBOLS = {"voltage", "current", "bv", "bi", "bi2"}


def _parse_asc(path: Path) -> dict[str, Any]:
    symbols: list[str] = []
    directives: list[str] = []
    comments: list[str] = []
    sources: list[str] = []
    slots: dict[str, dict[str, Any]] = {}
    pending_source = False
    pending_slot: dict[str, Any] | None = None

    def flush_slot() -> None:
        nonlocal pending_slot
        if pending_slot and pending_slot.get("instname"):
            symbol = SLOT_SYMBOL_NORMALIZE.get(pending_slot["symbol"], pending_slot["symbol"])
            slots[pending_slot["instname"]] = {
                "symbol": symbol,
                "value": pending_slot.get("value"),
                "value_si": parse_ltspice_value(pending_slot.get("value")),
            }
        pending_slot = None

    for line in path.read_text(encoding="cp1252", errors="replace").splitlines():
        sym = SYMBOL_RE.match(line)
        if sym:
            flush_slot()
            name = sym.group(1)
            symbols.append(name)
            pending_source = name.lower() in SOURCE_SYMBOLS
            if name.lower() in SLOT_SYMBOLS:
                pending_slot = {"symbol": name.lower()}
            continue
        attr = SYMATTR_RE.match(line)
        if attr:
            key, val = attr.group(1).lower(), attr.group(2).strip()
            if pending_slot is not None and key in ("instname", "value"):
                pending_slot[key] = val
            if pending_source and key in ("value", "value2"):
                sources.append(val)
            continue
        if line.upper().startswith("WINDOW "):
            continue  # part of the current instance block
        flush_slot()
        text = TEXT_RE.match(line)
        if text:
            content = text.group(1).strip()
            if content.startswith("!"):
                directives.append(content[1:].strip())
            elif content.startswith(";"):
                comments.append(content[1:].strip())
    flush_slot()

    analyses = sorted(
        {m.group(1).lower() for d in directives if (m := ANALYSIS_RE.match(d.strip()))}
    )
    return {
        "symbols": sorted(set(symbols)),
        "analyses": analyses,
        "directives": sorted(directives),
        "sources": sorted(set(sources)),
        "description": " ".join(comments)[:500],
        "passive_slots": dict(sorted(slots.items())),
    }


def categorize(name: str, parsed: dict[str, Any], overrides: dict[str, str]) -> str:
    if name in overrides:
        return overrides[name]
    haystack = f"{name} {' '.join(parsed['symbols'])} {parsed['description']}"
    for category, pattern in CATEGORY_RULES:
        if re.search(pattern, haystack, re.IGNORECASE):
            return category
    return "misc"


def build_catalog(
    examples_dir: Path = LTSPICE_EXAMPLES_DIR,
    overrides_path: Path = CIRCUIT_OVERRIDES,
) -> dict[str, dict[str, Any]]:
    overrides: dict[str, str] = {}
    if overrides_path.exists():
        overrides = {
            str(k): str(v) for k, v in (yaml.safe_load(overrides_path.read_text()) or {}).items()
        }

    catalog: dict[str, dict[str, Any]] = {}
    for asc in sorted(examples_dir.rglob("*.asc")):
        rel = asc.relative_to(examples_dir)
        parsed = _parse_asc(asc)
        group = rel.parts[0] if len(rel.parts) > 1 else "root"
        entry: dict[str, Any] = {
            "path": str(rel),
            "group": group,
            "category": (
                "product_demo"
                if group == "jigs" and asc.stem not in overrides
                else categorize(asc.stem, parsed, overrides)
            ),
            **parsed,
        }
        catalog[str(rel)] = entry
    return dict(sorted(catalog.items()))


def export_catalog(
    examples_dir: Path = LTSPICE_EXAMPLES_DIR,
    out: Path = CIRCUIT_CATALOG_JSON,
) -> Path:
    catalog = build_catalog(examples_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n")
    return out
