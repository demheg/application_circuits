"""we-model-tester command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .classify import classify, load_rules, metadata_for
from .config import CIRCUIT_CATALOG_JSON, INVENTORY_JSON, REPORTS_DIR
from .inventory import build_inventory, export_inventory


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text()) if path.exists() else None


def _inventory() -> dict[str, Any]:
    cached = _load_json(INVENTORY_JSON)
    return cached if cached is not None else build_inventory()


def _catalog() -> dict[str, Any]:
    data = _load_json(CIRCUIT_CATALOG_JSON)
    if data is None:
        from .circuit_catalog import build_catalog

        data = build_catalog()
    return dict(data)


def cmd_export_metadata(_args: argparse.Namespace) -> int:
    from .metadata_export import export_all

    for path in export_all():
        print(f"wrote {path}")
    return 0


def cmd_catalog_circuits(_args: argparse.Namespace) -> int:
    from .circuit_catalog import export_catalog

    out = export_catalog()
    catalog = _load_json(out)
    print(f"wrote {out} ({len(catalog)} circuits)")
    return 0


def cmd_inventory(_args: argparse.Namespace) -> int:
    out = export_inventory()
    inventory = _load_json(out)
    print(f"wrote {out} ({len(inventory)} articles)")
    return 0


def _classify_one(article: str, inventory: dict[str, Any]) -> dict[str, Any]:
    entry = inventory.get(article)
    result = classify(article, inventory_entry=entry)
    return result.as_dict()


def cmd_classify(args: argparse.Namespace) -> int:
    inventory = _inventory()
    if args.part:
        print(json.dumps(_classify_one(args.part, inventory), indent=2, sort_keys=True))
        return 0
    types, _ = load_rules()
    counts = dict.fromkeys(sorted(types), 0)
    for article in inventory:
        counts[_classify_one(article, inventory)["type"]] += 1
    print(json.dumps({k: v for k, v in counts.items() if v}, indent=2, sort_keys=True))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    from .report import build_report, write_report
    from .testplan import plan_for

    inventory = _inventory()
    catalog = _catalog()
    articles = [args.part] if args.part else sorted(inventory)[: args.limit]
    if not articles:
        print("no articles selected", file=sys.stderr)
        return 1

    reports_dir = Path(args.out)
    work_root = reports_dir / "runs" if args.keep_runs else None
    index: dict[str, Any] = {}
    for article in articles:
        entry = inventory.get(article)
        if entry is None and not args.part:
            continue
        result = classify(article, inventory_entry=entry)
        report = build_report(
            classification=result,
            plan=plan_for(result.type),
            inventory_entry=entry,
            metadata=metadata_for(article),
            catalog=catalog,
            simulate=not args.no_simulate,
            work_root=work_root,
        )
        out = write_report(report, reports_dir)
        index[article] = {
            "type": result.type,
            "rule_id": result.rule_id,
            "simulation_status": report["simulation"].get("status"),
            "report": out.name,
        }
        print(f"{article}: type={result.type} sim={report['simulation'].get('status')} -> {out}")

    (reports_dir / "index.json").write_text(
        json.dumps(dict(sorted(index.items())), indent=2, sort_keys=True) + "\n"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="we-model-tester",
        description="Classify WE SPICE models and test them in LTspice application circuits.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("export-metadata", help="export Altium .mdb metadata to JSON").set_defaults(
        func=cmd_export_metadata
    )
    sub.add_parser(
        "catalog-circuits", help="catalog shipped LTspice application circuits"
    ).set_defaults(func=cmd_catalog_circuits)
    sub.add_parser("inventory", help="parse WE .lib files into data/inventory.json").set_defaults(
        func=cmd_inventory
    )

    p_classify = sub.add_parser("classify", help="classify one part or summarize all")
    p_classify.add_argument("--part", help="WE article number (omit for a summary over all parts)")
    p_classify.set_defaults(func=cmd_classify)

    p_run = sub.add_parser("run", help="classify + simulate + JSON report")
    p_run.add_argument("--part", help="WE article number")
    p_run.add_argument("--all", action="store_true", help="run over the whole inventory")
    p_run.add_argument("--limit", type=int, default=10, help="max parts with --all (default 10)")
    p_run.add_argument("--out", default=str(REPORTS_DIR), help="reports output directory")
    p_run.add_argument("--no-simulate", action="store_true", help="classify only, skip LTspice")
    p_run.add_argument("--keep-runs", action="store_true", help="keep netlists/.raw under OUT/runs")
    p_run.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if (
        args.command == "run"
        and getattr(args, "all", False) is False
        and getattr(args, "part", None) is None
    ):
        print("run requires --part or --all", file=sys.stderr)
        return 2
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
