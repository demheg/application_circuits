"""Export the WE Altium metadata (.mdb Access databases) to normalized JSON.

Requires the ``mdbtools`` CLI (``mdb-tables`` / ``mdb-export``). Each table of
each database becomes part of one JSON object keyed by WE article number
(``Manufacturer Part Number``), with empty columns dropped for compactness.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
from pathlib import Path

from .config import ALTIUM_MDB_DIR, METADATA_DIR

KEY_COLUMN = "Manufacturer Part Number"


def _require_mdbtools() -> None:
    for tool in ("mdb-tables", "mdb-export"):
        if shutil.which(tool) is None:
            raise RuntimeError(
                f"{tool!r} not found on PATH; install mdbtools "
                "(e.g. 'sudo apt install mdbtools' or 'conda install -c conda-forge mdbtools')"
            )


def _tables(mdb: Path) -> list[str]:
    out = subprocess.run(
        ["mdb-tables", "-1", str(mdb)], capture_output=True, text=True, check=True
    ).stdout
    return [t.strip() for t in out.splitlines() if t.strip()]


def _export_table(mdb: Path, table: str) -> list[dict[str, str]]:
    out = subprocess.run(
        ["mdb-export", str(mdb), table], capture_output=True, text=True, check=True
    ).stdout
    rows: list[dict[str, str]] = []
    for row in csv.DictReader(io.StringIO(out)):
        rows.append({k: v for k, v in row.items() if k is not None and v not in (None, "")})
    return rows


def export_database(mdb: Path) -> dict[str, dict[str, str]]:
    records: dict[str, dict[str, str]] = {}
    for table in _tables(mdb):
        for row in _export_table(mdb, table):
            article = row.get(KEY_COLUMN, "").strip()
            if not article:
                continue
            row["_table"] = table
            row["_database"] = mdb.stem
            records.setdefault(article, row)
    return dict(sorted(records.items()))


def export_all(
    mdb_dir: Path = ALTIUM_MDB_DIR, out_dir: Path = METADATA_DIR
) -> list[Path]:
    """Export every .mdb in *mdb_dir* to ``<out_dir>/<database slug>.json``."""
    _require_mdbtools()
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for mdb in sorted(mdb_dir.glob("*.mdb")):
        records = export_database(mdb)
        slug = mdb.stem.lower().replace(" ", "_").replace("-", "_")
        out = out_dir / f"{slug}.json"
        out.write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
        written.append(out)
    return written
