# application_circuits

Deterministic tooling for testing Würth Elektronik SPICE models in LTspice
application circuits.

For each component model in the [WE LTspice library](https://github.com/WurthElektronik/LTspice-Library)
the tool:

1. **Classifies** the component type (X-capacitor, Y-capacitor, chip bead ferrite,
   power inductor, filter inductor, common-mode choke, …) with a deterministic,
   versioned rule table (`data/classification_rules.yaml`). Classification uses the
   Altium library metadata (primary) and the `.lib` model structure (fallback).
   Every decision records the rule that fired — nothing is guessed.
2. **Selects an application circuit** and test procedure from
   `data/testplan_map.yaml`, drawing on a catalog of the application circuits
   shipped with LTspice (`data/application_circuits.json`, generated).
3. **Runs the circuit** in LTspice (headless, via Wine batch mode) and emits a
   per-component JSON report in `reports/`.

## External dependencies (expected in the parent folder `~/Projects`)

| Path | What | Source |
| --- | --- | --- |
| `../we_ltspice_libs` | WE LTspice models (`sub/*.lib`, `sym/`) | `WurthElektronik/LTspice-Library` |
| `../Altium-Library/Database Libraries/Components/*.mdb` | Component metadata (Access DBs) | `WurthElektronik/Altium-Library` (sparse checkout of that folder only) |

Also required: LTspice XVII under Wine (`~/.wine/drive_c/Program Files/LTC/LTspiceXVII/XVIIx64.exe`)
and `mdbtools` (for reading the `.mdb` files).

## Setup

```sh
make setup          # venv + editable install + pre-commit hooks
```

## Usage

```sh
we-model-tester export-metadata           # .mdb -> data/metadata/*.json
we-model-tester catalog-circuits          # scan LTspice examples -> data/application_circuits.json
we-model-tester inventory                 # parse WE .lib files
we-model-tester classify --part 742792121 # classify one part
we-model-tester run --part 742792121      # classify + simulate + JSON report
we-model-tester run --all --limit 10      # batch
```

## Development workflow (local CI)

- Feature branches + pull requests; `main` stays green.
- Before merging, run `make check` (ruff format-check, ruff lint, mypy, pytest).
  `pre-commit` runs the same checks on every commit.
- End-to-end tests that drive LTspice via Wine are marked `e2e` and run with
  `make test-e2e`; they are excluded from the default `make test`.
- Determinism: pinned inputs (versioned rule tables), sorted JSON output, no
  wall-clock or random data in report payloads.
