"""Configuration for we-model-tester.

Everything machine-specific lives here and can be overridden with environment
variables, so the package can be dropped into a bigger project unchanged:

- ``WMT_LTSPICE_EXE``  - path to the LTspice executable (XVIIx64.exe)
- ``WMT_WE_LTSPICE_LIB`` - path to the WE LTspice library checkout (needs sub/)
- ``WMT_DATA_DIR`` / ``WMT_CIRCUITS_DIR`` / ``WMT_REPORTS_DIR`` - data locations

LTspice runs on Windows; see runner.py for why Wine appears in the command
line and how to remove it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parents[1]

DATA_DIR = Path(os.environ.get("WMT_DATA_DIR", REPO_ROOT / "data"))
CIRCUITS_DIR = Path(os.environ.get("WMT_CIRCUITS_DIR", REPO_ROOT / "circuits"))
REPORTS_DIR = Path(os.environ.get("WMT_REPORTS_DIR", REPO_ROOT / "reports"))

CLASSIFICATION_RULES = DATA_DIR / "classification_rules.yaml"
TESTPLAN_MAP = DATA_DIR / "testplan_map.yaml"

WE_LTSPICE_LIB = Path(os.environ.get("WMT_WE_LTSPICE_LIB", REPO_ROOT.parent / "we_ltspice_libs"))
WE_SUB_DIR = WE_LTSPICE_LIB / "sub"

_DEFAULT_LTSPICE = (
    Path("C:/Program Files/LTC/LTspiceXVII/XVIIx64.exe")
    if sys.platform == "win32"
    else Path.home() / ".wine/drive_c/Program Files/LTC/LTspiceXVII/XVIIx64.exe"
)
LTSPICE_EXE = Path(os.environ.get("WMT_LTSPICE_EXE", _DEFAULT_LTSPICE))

INVENTORY_JSON = DATA_DIR / "inventory.json"


def wine_path(unix_path: Path) -> str:
    """Convert an absolute Unix path to a Wine Z:-drive path for use inside netlists."""
    return "Z:" + str(unix_path.resolve()).replace("/", "\\")
