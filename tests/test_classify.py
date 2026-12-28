"""Golden tests for the deterministic classifier.

Each fixture pairs minimal evidence (as collected from a .lib header and/or
Altium metadata) with the expected component type and rule id.
"""

from __future__ import annotations

import pytest

from we_model_tester.classify import classify, load_rules

GOLDEN = [
    # (article, inventory_entry, metadata, expected_type, expected_rule)
    (
        "885382206003",
        {"kinds": "Film Capacitors", "matchcode": "WCAP-FTXX", "subckt": "885382206003"},
        {"Description": "WCAP-FTXX Film Capacitor X2, 275VAC, 0.1uF"},
        "x_capacitor",
        "cap_x_safety",
    ),
    (
        "890404123001CS",
        {"kinds": "Flim Capacitors", "matchcode": "WCAP-FTY2", "subckt": "890404123001CS_1nF"},
        {"Safety Class": "Y2", "Description": "WCAP-FTY2 Film Capacitor"},
        "y_capacitor",
        "cap_y_safety",
    ),
    (
        "890404123003CS",
        {"kinds": "Flim Capacitors", "matchcode": "WCAP-FTY2", "subckt": "890404123003CS_2.2nF"},
        {"Description": "WCAP-FTY2 , THT, 2.2nF, 300V (AC)", "Product Series": "WCAP-FTY2"},
        "y_capacitor",
        "cap_y_series",
    ),
    (
        "885012205038",
        {"kinds": "MLCCs - Multilayer Ceramic Chip Capacitors", "matchcode": "WCAP-CSGP"},
        None,
        "mlcc",
        "cap_mlcc",
    ),
    (
        "742792121",
        {"kinds": "SMT EMI Suppression Ferrite Bead", "matchcode": "WE-CBF"},
        None,
        "chip_bead_ferrite",
        "ferrite_bead",
    ),
    (
        "744042004",
        {"kinds": "SMT Power Inductor", "matchcode": "WE-PD"},
        None,
        "power_inductor",
        "mag_power",
    ),
    (
        "744723001",
        {"kinds": "Line Filter", "matchcode": "WE-SL"},
        None,
        "filter_inductor",
        "mag_filter",
    ),
    (
        "744231",
        {"kinds": "SMT Common Mode Line Filter", "matchcode": "WE-SL2"},
        None,
        "common_mode_choke",
        "mag_common_mode",
    ),
    (
        "750315240",
        {"kinds": "Push-Pull Transformers", "matchcode": "WE-PPTI"},
        None,
        "transformer",
        "mag_transformer",
    ),
    (
        "860020378018",
        {"kinds": "Aluminum Electrolytic Capacitors", "matchcode": "WCAP-AI3H"},
        None,
        "aluminum_electrolytic",
        "cap_alu",
    ),
    (
        "744917039",
        {"kinds": None, "matchcode": None, "subckt": "0603_744917039_3.9n"},
        {"Description": "WE-KI HC SMT High Current Wire Wound Ceramic Inductor"},
        "unknown",
        None,  # no kinds header -> no rule matches; metadata regexes don't cover this yet
    ),
]


@pytest.mark.parametrize(
    "article,inventory_entry,metadata,expected_type,expected_rule", GOLDEN
)
def test_classify_golden(article, inventory_entry, metadata, expected_type, expected_rule):
    _, rules = load_rules()
    result = classify(
        article, inventory_entry=inventory_entry, metadata=metadata, rules=rules
    )
    assert result.type == expected_type
    assert result.rule_id == expected_rule


def test_rules_reference_declared_types():
    types, rules = load_rules()
    assert rules, "rule table must not be empty"
    assert "unknown" in types


def test_classification_is_deterministic():
    _, rules = load_rules()
    entry = {"kinds": "SMT Power Inductor", "matchcode": "WE-PD"}
    first = classify("744042004", inventory_entry=entry, rules=rules)
    second = classify("744042004", inventory_entry=entry, rules=rules)
    assert first.as_dict() == second.as_dict()
