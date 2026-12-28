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
2. **Selects an application circuit** from the circuits shipped with LTspice
   (cataloged in `data/application_circuits.json`, generated) via
   `data/testplan_map.yaml`: per component type a list of candidate circuits,
   each with a *slot* (the component instance to replace) and a *probe* net.
   Among the candidates, the slot whose nominal value is closest to the part's
   primary value wins (log scale, same physical quantity only).
3. **Runs the circuit twice** in LTspice (headless, via Wine) — unmodified
   (baseline) and with the WE model substituted into the slot — and emits a
   per-component JSON report in `reports/` comparing the probe waveform.

Substitution keeps the schematic untouched: the slot instance keeps its symbol
and position; only its electrical binding changes (`Prefix` → `X`, `Value` →
WE model name) and the model library is included with `.inc`. For 4-pin
magnetics (common-mode chokes, coupled inductors, 2-winding transformers) a
pair of coupled inductors plus their `K` statement is replaced by the WE
subcircuit in the generated netlist. LTspice is driven as `-netlist`
(schematic → netlist) followed by `-b` (batch run), because `-b` directly on
an `.asc` hangs under Wine.

No jigs or synthetic test harnesses are used — only the application circuits
that ship with LTspice (`examples/Educational`, `examples/jigs`).

Coverage: ~89% of the ~10k WE library articles are simulatable this way
(all 2-terminal capacitors, ferrites, inductors, resistors, TVS diodes and
LEDs, plus 4-pin common-mode chokes/coupled inductors/transformers). The rest
is skipped with a recorded reason: antennas and optocouplers (no matching
slots in shipped circuits), encrypted power modules, and magnetics with more
than 4 pins (aux-winding transformers, 3-winding chokes).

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
