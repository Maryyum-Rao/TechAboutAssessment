import pytest
from datetime import date
from clean import parse_date, parse_money, canonical_domain

def test_money_pkr():
    assert parse_money("PKR 1,200")[0] == 1200

def test_money_parentheses():
    assert parse_money("(PKR 750)")[0] == -750

def test_money_usd_is_rejected():
    assert parse_money("USD 25")[0] is None
    assert parse_money("USD 25")[1] == "non-PKR currency"

def test_money_blank():
    assert parse_money("")[1] == "blank amount"

def test_date_iso():
    assert parse_date("2025-12-25")[0] == date(2025, 12, 25)

def test_date_ambiguous_uses_documented_dmy_rule():
    assert parse_date("05/06/2025")[0] == date(2025, 6, 5)

def test_date_impossible():
    assert parse_date("31/02/2026")[0] is None

def test_domain_normalization():
    assert canonical_domain(" https://WWW.Example.PK/path/ ")[0] == "example.pk"

def test_domain_blank():
    assert canonical_domain("")[0] is None
