"""Parse the shipped test circuits (circuits/*.asc) into a slot catalog.

Only what test-plan selection needs: per circuit the replaceable component
instances (slots) with their nominal values, and the analysis types present.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import CIRCUITS_DIR
from .values import parse_ltspice_value

# Schematic symbols whose instances a WE model can replace. "ind2" (dotted
# inductor) is normalized to "ind"; LTspice writes the varistor path with a
# doubled backslash.
SLOT_SYMBOLS = {
    "cap",
    "ind",
    "ind2",
    "res",
    "ferrite",
    "diode",
    "led",
    "varactor",
    "specialfunctions\\\\varistor",
}
SLOT_SYMBOL_NORMALIZE = {"ind2": "ind", "specialfunctions\\\\varistor": "varistor"}

SYMBOL_RE = re.compile(r"^SYMBOL\s+(\S+)", re.IGNORECASE)
TEXT_RE = re.compile(r"^TEXT\s+\S+\s+\S+\s+\S+\s+\S+\s+(.*)$", re.IGNORECASE)
SYMATTR_RE = re.compile(r"^SYMATTR\s+(\S+)\s+(.*)$", re.IGNORECASE)
ANALYSIS_RE = re.compile(r"^\.(tran|ac|dc|op|noise|tf)\b", re.IGNORECASE)


def parse_asc(path: Path) -> dict[str, Any]:
    slots: dict[str, dict[str, Any]] = {}
    directives: list[str] = []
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
            if name.lower() in SLOT_SYMBOLS:
                pending_slot = {"symbol": name.lower()}
            continue
        attr = SYMATTR_RE.match(line)
        if attr:
            if pending_slot is not None and attr.group(1).lower() in ("instname", "value"):
                pending_slot[attr.group(1).lower()] = attr.group(2).strip()
            continue
        if line.upper().startswith("WINDOW "):
            continue  # part of the current instance block
        flush_slot()
        text = TEXT_RE.match(line)
        if text and text.group(1).strip().startswith("!"):
            directives.append(text.group(1).strip()[1:].strip())
    flush_slot()

    analyses = sorted(
        {m.group(1).lower() for d in directives if (m := ANALYSIS_RE.match(d.strip()))}
    )
    return {
        "analyses": analyses,
        "passive_slots": dict(sorted(slots.items())),
    }


def build_catalog(circuits_dir: Path = CIRCUITS_DIR) -> dict[str, dict[str, Any]]:
    """Catalog of the shipped test circuits, keyed by file name."""
    catalog: dict[str, dict[str, Any]] = {}
    for asc in sorted(circuits_dir.glob("*.asc")):
        catalog[asc.name] = {"path": asc.name, **parse_asc(asc)}
    return catalog
