"""Deterministic rule-based component classification.

Rules come from ``data/classification_rules.yaml`` and are evaluated in file
order; the first rule whose conditions all match wins. Conditions are
case-insensitive regexes matched against evidence fields collected from the
LTspice .lib header and the Altium metadata record.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .config import CLASSIFICATION_RULES, METADATA_DIR


@dataclass(frozen=True)
class Rule:
    id: str
    type: str
    match: dict[str, str]


@dataclass
class Classification:
    article: str
    type: str
    rule_id: str | None
    evidence: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "article": self.article,
            "type": self.type,
            "rule_id": self.rule_id,
            "evidence": self.evidence,
        }


def load_rules(path: Path = CLASSIFICATION_RULES) -> tuple[dict[str, str], list[Rule]]:
    doc = yaml.safe_load(path.read_text())
    types = {str(k): str(v) for k, v in doc["types"].items()}
    rules = [
        Rule(id=str(r["id"]), type=str(r["type"]), match={k: str(v) for k, v in r["match"].items()})
        for r in doc["rules"]
    ]
    known = set(types)
    for rule in rules:
        if rule.type not in known:
            raise ValueError(f"rule {rule.id!r} references undeclared type {rule.type!r}")
    return types, rules


@lru_cache(maxsize=1)
def _load_metadata(metadata_dir: str = str(METADATA_DIR)) -> dict[str, dict[str, Any]]:
    """All exported metadata records, keyed by article number."""
    records: dict[str, dict[str, Any]] = {}
    for path in sorted(Path(metadata_dir).glob("*.json")):
        for article, record in json.loads(path.read_text()).items():
            records.setdefault(article, record)
    return records


def metadata_for(article: str) -> dict[str, Any] | None:
    return _load_metadata().get(article)


def _evidence_texts(
    inventory_entry: dict[str, Any] | None, metadata: dict[str, Any] | None
) -> dict[str, str]:
    inv = inventory_entry or {}
    meta_values = [str(v) for v in (metadata or {}).values() if isinstance(v, str | int | float)]
    return {
        "kinds": str(inv.get("kinds") or ""),
        "matchcode": str(inv.get("matchcode") or ""),
        "subckt": str(inv.get("subckt") or ""),
        "metadata": " | ".join(meta_values),
    }


def classify(
    article: str,
    inventory_entry: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    rules: list[Rule] | None = None,
) -> Classification:
    if rules is None:
        _, rules = load_rules()
    if metadata is None:
        metadata = metadata_for(article)

    texts = _evidence_texts(inventory_entry, metadata)
    for rule in rules:
        matched = True
        for key, pattern in rule.match.items():
            negate = key.endswith("_not")
            field_key = key[: -len("_not")] if negate else key
            text = texts.get(field_key, "")
            hit = re.search(pattern, text, re.IGNORECASE) is not None
            if hit == negate:
                matched = False
                break
        if matched:
            return Classification(
                article=article,
                type=rule.type,
                rule_id=rule.id,
                evidence={
                    "kinds": texts["kinds"] or None,
                    "matchcode": texts["matchcode"] or None,
                    "subckt": texts["subckt"] or None,
                    "has_metadata": metadata is not None,
                },
            )
    return Classification(
        article=article,
        type="unknown",
        rule_id=None,
        evidence={
            "kinds": texts["kinds"] or None,
            "matchcode": texts["matchcode"] or None,
            "subckt": texts["subckt"] or None,
            "has_metadata": metadata is not None,
        },
    )
