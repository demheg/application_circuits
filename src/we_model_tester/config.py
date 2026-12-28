"""Paths to external resources, overridable via environment variables."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECTS_DIR = REPO_ROOT.parent

DATA_DIR = REPO_ROOT / "data"
METADATA_DIR = DATA_DIR / "metadata"
REPORTS_DIR = REPO_ROOT / "reports"
CIRCUITS_DIR = REPO_ROOT / "circuits"

WE_LTSPICE_LIB = Path(os.environ.get("WMT_WE_LTSPICE_LIB", PROJECTS_DIR / "we_ltspice_libs"))
WE_SUB_DIR = WE_LTSPICE_LIB / "sub"

ALTIUM_MDB_DIR = Path(
    os.environ.get(
        "WMT_ALTIUM_MDB_DIR",
        PROJECTS_DIR / "Altium-Library" / "Database Libraries" / "Components",
    )
)

LTSPICE_EXE = Path(
    os.environ.get(
        "WMT_LTSPICE_EXE",
        Path.home() / ".wine/drive_c/Program Files/LTC/LTspiceXVII/XVIIx64.exe",
    )
)
LTSPICE_EXAMPLES_DIR = Path(
    os.environ.get(
        "WMT_LTSPICE_EXAMPLES",
        LTSPICE_EXE.parent / "examples",
    )
)

CLASSIFICATION_RULES = DATA_DIR / "classification_rules.yaml"
TESTPLAN_MAP = DATA_DIR / "testplan_map.yaml"
CIRCUIT_OVERRIDES = DATA_DIR / "circuit_overrides.yaml"

INVENTORY_JSON = DATA_DIR / "inventory.json"
CIRCUIT_CATALOG_JSON = DATA_DIR / "application_circuits.json"


def wine_path(unix_path: Path) -> str:
    """Convert an absolute Unix path to a Wine Z:-drive path for use inside netlists."""
    return "Z:" + str(unix_path.resolve()).replace("/", "\\")
