"""Parsing of SI values from LTspice attribute strings and WE model names."""

from __future__ import annotations

import re

# LTspice suffixes: m = milli, MEG = mega (case-insensitive otherwise).
_LTSPICE_RE = re.compile(r"^([0-9]*\.?[0-9]+)\s*(meg|k|m|u|µ|n|p|f|g|t)?", re.IGNORECASE)
_LTSPICE_SCALE = {
    "t": 1e12,
    "g": 1e9,
    "meg": 1e6,
    "k": 1e3,
    "m": 1e-3,
    "u": 1e-6,
    "µ": 1e-6,
    "n": 1e-9,
    "p": 1e-12,
    "f": 1e-15,
}
_UNIT_STRIP_RE = re.compile(r"(ohm|ω|Ω|farad|henry|[fhs])?\s*$", re.IGNORECASE)

# WE subckt names carry the primary value as last token, e.g.
# "0402_885012005083_2.2pF", "1206_742792121_300ohm", "0603_744917039_3.9n".
_WE_VALUE_RE = re.compile(
    r"_([0-9]+(?:[.,][0-9]+)?)(pf|nf|uf|µf|mf|f|nh|uh|µh|mh|h|n|u|kohm|k|ohm|r)(?:_\d+)?$",
    re.IGNORECASE,
)
_WE_SCALE = {
    "pf": 1e-12,
    "nf": 1e-9,
    "uf": 1e-6,
    "µf": 1e-6,
    "mf": 1e-3,
    "f": 1.0,
    "nh": 1e-9,
    "uh": 1e-6,
    "µh": 1e-6,
    "mh": 1e-3,
    "h": 1.0,
    "n": 1e-9,
    "u": 1e-6,  # bare n/u are henries in WE inductor names
    "kohm": 1e3,
    "k": 1e3,
    "ohm": 1.0,
    "r": 1.0,
}
_WE_KIND = {
    **dict.fromkeys(("pf", "nf", "uf", "µf", "mf", "f"), "F"),
    **dict.fromkeys(("nh", "uh", "µh", "mh", "h", "n", "u"), "H"),
    **dict.fromkeys(("kohm", "k", "ohm", "r"), "ohm"),
}

# Physical quantity a schematic slot expects, by symbol kind.
SLOT_KIND = {"cap": "F", "ind": "H", "res": "ohm", "ferrite": "ohm"}


def parse_ltspice_value(text: str | None) -> float | None:
    """Parse an LTspice value attribute like ``5725p``, ``16m``, ``70K``.

    Returns None for parametrized values (``{C}``, ``2*L``) and non-values.
    """
    if not text:
        return None
    cleaned = _UNIT_STRIP_RE.sub("", text.strip())
    match = _LTSPICE_RE.match(cleaned)
    if not match or match.end() != len(cleaned):
        return None
    scale = _LTSPICE_SCALE.get((match.group(2) or "").lower(), 1.0)
    return float(match.group(1)) * scale


def parse_we_model(subckt: str | None) -> tuple[float, str] | None:
    """Parse the primary value and its physical kind (F/H/ohm) from a WE subckt name."""
    if not subckt:
        return None
    match = _WE_VALUE_RE.search(subckt.strip())
    if not match:
        return None
    number = float(match.group(1).replace(",", "."))
    unit = match.group(2).lower()
    return number * _WE_SCALE[unit], _WE_KIND[unit]


def parse_we_model_value(subckt: str | None) -> float | None:
    """Parse the primary value from a WE subckt name (farads, henries, or ohms)."""
    parsed = parse_we_model(subckt)
    return parsed[0] if parsed else None
