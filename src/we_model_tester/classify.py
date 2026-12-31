"""Deterministic rule-based component classification.

Rules come from ``data/classification_rules.yaml`` and are evaluated in file
order; the first rule whose conditions all match wins. Conditions are
case-insensitive regexes matched against evidence fields collected from the
LTspice .lib header (``kinds``, ``matchcode``, ``subckt``) and, when the
embedding project provides it, a metadata record for the article (e.g. from
the Würth Elektronik Altium database — pass it as the ``metadata`` argument;
any string fields it contains are searched as one blob).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .config import CLASSIFICATION_RULES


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
