"""Parse the WE LTspice library (sub/*.lib) into a model inventory.

Each .lib file carries a WE header (``* Kinds:``, ``* Matchcode:``) and one or
more ``.subckt`` definitions whose names usually embed the WE article number
(e.g. ``0402_885012005083_2.2pF`` -> article ``885012005083``).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import INVENTORY_JSON, WE_SUB_DIR

# WE article numbers: 9-12 digits with an optional alpha suffix (e.g. "890404123001CS").
ARTICLE_RE = re.compile(r"\d{9,12}(?:[A-Z]{1,4})?")
HEADER_RE = re.compile(r"^\*\s*(Kinds|Matchcode|Version)\s*:\s*(.+?)\s*$")
SUBCKT_RE = re.compile(r"^\.subckt\s+(\S+)\s+(.*?)\s*$", re.IGNORECASE)
ENDS_RE = re.compile(r"^\.ends\b", re.IGNORECASE)
ENCRYPTED_MARKER = "LTspice Encrypted File"


@dataclass
class SubcktModel:
    name: str
    nodes: list[str]
    articles: list[str]
    n_lines: int
    element_kinds: dict[str, int]  # SPICE element letter -> count, e.g. {"R": 2, "C": 1}
    has_coupling: bool  # K (mutual inductance) statement present

    @property
    def node_count(self) -> int:
        return len(self.nodes)


@dataclass
class LibFile:
    file: str
    kinds: str | None
    matchcode: str | None
    version: str | None
    encrypted: bool
    subckts: list[SubcktModel] = field(default_factory=list)


def _element_kinds(lines: list[str]) -> dict[str, int]:
    kinds: dict[str, int] = {}
    for line in lines:
        token = line.strip()
        if not token or token.startswith(("*", ".")):
            continue
        letter = token[0].upper()
        kinds[letter] = kinds.get(letter, 0) + 1
    return dict(sorted(kinds.items()))


def parse_lib(path: Path) -> LibFile:
    text = path.read_text(encoding="utf-8", errors="replace")
    kinds = matchcode = version = None
    subckts: list[SubcktModel] = []
    current_name: str | None = None
    current_nodes: list[str] = []
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_name
        if current_name is None:
            return
        subckts.append(
            SubcktModel(
                name=current_name,
                nodes=current_nodes,
                articles=sorted(set(ARTICLE_RE.findall(current_name))),
                n_lines=len(current_lines),
                element_kinds=_element_kinds(current_lines),
                has_coupling=any(line.lstrip()[:1].upper() == "K" for line in current_lines),
            )
        )
        current_name = None

    for line in text.splitlines():
        header = HEADER_RE.match(line)
        if header and current_name is None:
            key, value = header.group(1), header.group(2)
            if key == "Kinds":
                kinds = value
            elif key == "Matchcode":
                matchcode = value
            else:
                version = value
            continue
        subckt = SUBCKT_RE.match(line)
        if subckt:
            flush()
            current_name = subckt.group(1)
            current_nodes = subckt.group(2).split()
            current_lines = []
            continue
        if ENDS_RE.match(line):
            flush()
            continue
        if current_name is not None:
            current_lines.append(line)
    flush()

    return LibFile(
        file=path.name,
        kinds=kinds,
        matchcode=matchcode,
        version=version,
        encrypted=ENCRYPTED_MARKER in text[:4096],
        subckts=subckts,
    )


def build_inventory(sub_dir: Path = WE_SUB_DIR) -> dict[str, dict[str, object]]:
    """Return the inventory keyed by WE article number."""
    by_article: dict[str, dict[str, object]] = {}
    for lib_path in sorted(sub_dir.glob("*.lib")):
        lib = parse_lib(lib_path)
        for model in lib.subckts:
            entry: dict[str, object] = {
                "lib_file": lib.file,
                "kinds": lib.kinds,
                "matchcode": lib.matchcode,
                "lib_version": lib.version,
                "encrypted": lib.encrypted,
                "subckt": model.name,
                "node_count": model.node_count,
                "element_kinds": model.element_kinds,
                "has_coupling": model.has_coupling,
            }
            for article in model.articles:
                by_article.setdefault(article, entry)
    return dict(sorted(by_article.items()))


def export_inventory(sub_dir: Path = WE_SUB_DIR, out: Path = INVENTORY_JSON) -> Path:
    inventory = build_inventory(sub_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n")
    return out
