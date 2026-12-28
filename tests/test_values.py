"""Tests for SI value parsing."""

from __future__ import annotations

import pytest

from we_model_tester.values import (
    parse_ltspice_value,
    parse_we_model,
    parse_we_model_value,
)


def test_parse_ltspice_value_basic():
    assert parse_ltspice_value("5725p") == pytest.approx(5725e-12)
    assert parse_ltspice_value("16m") == pytest.approx(16e-3)
    assert parse_ltspice_value("70K") == pytest.approx(70e3)
    assert parse_ltspice_value("2.95u") == pytest.approx(2.95e-6)
    assert parse_ltspice_value("10Meg") == pytest.approx(10e6)
    assert parse_ltspice_value("22p") == pytest.approx(22e-12)
    assert parse_ltspice_value("400µ") == pytest.approx(400e-6)


def test_parse_ltspice_value_rejects_params():
    assert parse_ltspice_value("{C}") is None
    assert parse_ltspice_value("2*L") is None
    assert parse_ltspice_value(None) is None
    assert parse_ltspice_value("") is None
    assert parse_ltspice_value("PULSE(0 5 0)") is None


def test_parse_we_model_value():
    assert parse_we_model_value("0402_885012005083_2.2pF") == pytest.approx(2.2e-12)
    assert parse_we_model_value("1206_742792121_300ohm") == pytest.approx(300.0)
    assert parse_we_model_value("0603_744917039_3.9n") == pytest.approx(3.9e-9)
    assert parse_we_model_value("890324022007_15nF") == pytest.approx(15e-9)
    assert parse_we_model_value("890404123001CS_1nF") == pytest.approx(1e-9)


def test_parse_we_model_kind():
    assert parse_we_model("0402_885012005083_2.2pF")[1] == "F"
    assert parse_we_model("1206_742792121_300ohm")[1] == "ohm"
    assert parse_we_model("0603_744917039_3.9n")[1] == "H"


def test_parse_we_model_value_unknown():
    assert parse_we_model_value("WE-CBF") is None
    assert parse_we_model_value(None) is None
    assert parse_we_model(None) is None
