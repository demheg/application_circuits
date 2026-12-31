"""we-model-tester command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .catalog import build_catalog
from .classify import classify, load_rules
from .config import INVENTORY_JSON, REPORTS_DIR
from .inventory import build_inventory, export_inventory


def _inventory() -> dict[str, Any]:
    if INVENTORY_JSON.exists():
        return dict(json.loads(INVENTORY_JSON.read_text()))
    return build_inventory()


def cmd_inventory(_args: argparse.Namespace) -> int:
    out = export_inventory()
    print(f"wrote {out} ({len(json.loads(out.read_text()))} articles)")
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    catalog = build_catalog()
    if args.show:
        print(json.dumps(catalog, indent=2, sort_keys=True))
    else:
        print(f"{len(catalog)} test circuits in the catalog")
    return 0


def _classify_one(article: str, inventory: dict[str, Any]) -> dict[str, Any]:
    return classify(article, inventory_entry=inventory.get(article)).as_dict()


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
    catalog = build_catalog()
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
            metadata=None,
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

    sub.add_parser("inventory", help="parse WE .lib files into data/inventory.json").set_defaults(
        func=cmd_inventory
    )
    p_catalog = sub.add_parser("catalog", help="list the shipped test circuits")
    p_catalog.add_argument("--show", action="store_true", help="print the full catalog JSON")
    p_catalog.set_defaults(func=cmd_catalog)

    p_classify = sub.add_parser("classify", help="classify one part or summarize all")
    p_classify.add_argument("--part", help="WE article number (omit for a summary over all parts)")
    p_classify.set_defaults(func=cmd_classify)

    p_run = sub.add_parser("run", help="classify + simulate + JSON report")
    p_run.add_argument("--part", help="WE article number")
    p_run.add_argument("--all", action="store_true", help="run over the whole inventory")
    p_run.add_argument("--limit", type=int, default=10, help="max parts with --all (default 10)")
    p_run.add_argument("--out", default=str(REPORTS_DIR), help="reports output directory")
    p_run.add_argument("--no-simulate", action="store_true", help="classify only, skip LTspice")
    p_run.add_argument("--keep-runs", action="store_true", help="keep run dirs under OUT/runs")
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
