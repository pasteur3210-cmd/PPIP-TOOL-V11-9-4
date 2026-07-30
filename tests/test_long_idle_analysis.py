from datetime import date
from core.long_idle_analyzer import normalize_model_name, _add_months


def test_model_name_normalization():
    assert normalize_model_name("GRG-4362-CTN-P1 (738124-006)") == "GRG-4362-CTN"
    assert normalize_model_name("GRG-4362-CTN-P2(738124-007)") == "GRG-4362-CTN"
    assert normalize_model_name("GRG-4284t-ALE (301138-023)") == "GRG-4284t-ALE"


def test_calendar_six_month_rule():
    assert _add_months(date(2025, 10, 1), 6) == date(2026, 4, 1)
    assert not (date(2026, 4, 1) > _add_months(date(2025, 10, 1), 6))
    assert date(2026, 4, 2) > _add_months(date(2025, 10, 1), 6)


def test_as_of_date_fallback_rule_basis():
    previous = date(2025, 10, 1)
    as_of_date = date(2026, 7, 20)
    assert as_of_date > _add_months(previous, 6)
