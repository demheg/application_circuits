# we-model-tester

Deterministic testing of Würth Elektronik SPICE models in LTspice application
circuits. Designed as a self-contained package to embed in a bigger project.

For each component model in the [WE LTspice library](https://github.com/WurthElektronik/LTspice-Library)
the tool:

1. **Classifies** the component type (X-capacitor, Y-capacitor, chip bead
   ferrite, power inductor, filter inductor, common-mode choke, …) with a
   deterministic, versioned rule table (`data/classification_rules.yaml`).
   Every decision records the rule that fired — nothing is guessed.
2. **Selects an application circuit** from the 17 test circuits shipped in
   `circuits/` (see `circuits/README.md` for the naming scheme and the
   original LTspice example each circuit came from). Selection
   (`data/testplan_map.yaml`) is deterministic: among the candidates with a
   compatible slot, the one whose nominal value is closest to the part's
   primary value wins (log scale, same physical quantity only).
3. **Runs the circuit twice** in LTspice — unmodified (baseline) and with the
   WE model substituted into the slot — and emits a per-component JSON report
   in `reports/` comparing the probe waveform between the two runs.

Substitution keeps the schematic untouched: the slot instance keeps its symbol
and position; only its electrical binding changes (`Prefix` → `X`, `Value` →
WE model name) and the model library is included with `.inc`. For 4-pin
magnetics (common-mode chokes, coupled inductors, 2-winding transformers) a
pair of coupled inductors plus their `K` statement is replaced by the WE
subcircuit in the generated netlist.

## Requirements

- Python ≥ 3.11; `pip install .` (deps: PyLTSpice, PyYAML; pandas is unused)
- LTspice XVII installed (circuits that contain ADI ICs resolve their models
  from the local installation)
- A checkout of the WE LTspice library (anywhere; point `WMT_WE_LTSPICE_LIB`
  at it). Default: `../we_ltspice_libs` next to this repo.

All paths are environment variables (`WMT_LTSPICE_EXE`,
`WMT_WE_LTSPICE_LIB`, `WMT_DATA_DIR`, `WMT_CIRCUITS_DIR`,
`WMT_REPORTS_DIR`) — see `src/we_model_tester/config.py`.

## Usage

```sh
we-model-tester inventory                 # parse WE .lib files
we-model-tester catalog [--show]          # list the 17 test circuits
we-model-tester classify --part 742792121 # classify one part
we-model-tester run --part 742792121      # classify + simulate + JSON report
we-model-tester run --all --limit 10      # batch
```

Embedding in a bigger project: import `we_model_tester` and call
`classify()`, `plan_for()`, `select_application()`, `run_in_application()`,
`build_report()`. Optional component metadata (e.g. from the WE Altium
database) can be passed to `classify(metadata=...)` and
`build_report(metadata=...)`; it is used as extra classification evidence and
copied into the report, but it is not required.

## Windows note: why Wine appears in the code

This package was developed on Linux, where LTspice (a Windows program) runs
under Wine. The invocation is centralized in `runner.py`:

- `_ltspice_cmd()` prefixes commands with `wine` on non-Windows platforms;
  on Windows (`sys.platform == "win32"`) it runs `XVIIx64.exe` directly.
- `_host_path()` converts paths to Wine `Z:\...` form on Linux; on Windows
  plain paths are used.
- `config.LTSPICE_EXE` defaults to `C:/Program Files/LTC/LTspiceXVII/XVIIx64.exe`
  on Windows (override with `WMT_LTSPICE_EXE`).

So on Windows nothing needs to change — but if you want to remove Wine
support entirely, delete the `wine` prefix in `_ltspice_cmd()` and the
`wine_path()` conversion in `_host_path()`/`config.py`. Keep the two-step
`-netlist` → `-b` execution either way: it is deterministic, and `-b`
directly on an `.asc` hangs under Wine.

## Development

- `make setup` — venv + editable install + pre-commit hooks
- `make check` — ruff format-check + lint, mypy strict, pytest
- Feature branches + pull requests; `make check` must be green before merge
- End-to-end tests driving real LTspice are marked `e2e`: `make test-e2e`
