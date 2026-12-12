import pytest

from travelpay.parser import ParseError, parse_contract


def test_parses_structured_offer():
    text = """Facility: Riverbend Medical Center
Base rate: $42/hr
Housing stipend: $1,300/week
Meal stipend: $350/week
Overtime rate: $63/hr
Guaranteed hours: 36/week
Contract length: 13 weeks
"""
    contract = parse_contract(text, "fallback")
    assert contract.name == "Riverbend Medical Center"
    assert contract.base_rate == 42.0
    assert contract.housing_stipend == 1300.0
    assert contract.meal_stipend == 350.0
    assert contract.overtime_rate == 63.0
    assert contract.guaranteed_hours == 36.0
    assert contract.contract_weeks == 13.0
    assert contract.missing_terms() == []


def test_parses_terse_recruiter_text_and_shift_pattern():
    text = (
        "Facility: Pine Grove\n"
        "$40/hr base, 3x12 guaranteed, housing $1,500/week, meals $400/wk, 13-week contract."
    )
    contract = parse_contract(text)
    assert contract.base_rate == 40.0
    assert contract.guaranteed_hours == 36.0
    assert contract.housing_stipend == 1500.0
    assert contract.meal_stipend == 400.0
    assert contract.contract_weeks == 13.0
    assert "Interpreted 3x12 as 36 scheduled hours per week." in contract.notes


def test_finds_unlabeled_hourly_rate_on_a_mixed_line():
    text = "Hospital: Test\n$2,000/month housing, $400/month meals, 40 hours/week guaranteed, $40/hour, 13 weeks"
    contract = parse_contract(text)
    assert contract.base_rate == 40.0
    assert contract.housing_stipend == 461.54
    assert contract.meal_stipend == 92.31
    assert contract.guaranteed_hours == 40.0


def test_converts_monthly_stipends_to_weekly():
    text = (
        "Hospital: Lakeview\nBase: $50/hr\nHousing: $2,000/month\n"
        "Meals: $400/month\nGuaranteed hours: 36/week\nContract: 8 weeks"
    )
    contract = parse_contract(text)
    assert contract.housing_stipend == 461.54
    assert contract.meal_stipend == 92.31
    assert "Housing stipend converted from monthly to weekly." in contract.notes
    assert "Meal stipend converted from monthly to weekly." in contract.notes


def test_converts_daily_stipends_to_weekly():
    text = (
        "Base: $40/hr\nHousing: $100/day\nMeals: $50/day\n"
        "36 hours guaranteed\n13 weeks"
    )
    contract = parse_contract(text)
    assert contract.housing_stipend == 700.0
    assert contract.meal_stipend == 350.0
    assert "Housing stipend converted from daily to weekly." in contract.notes
    assert "Meal stipend converted from daily to weekly." in contract.notes


def test_stipends_without_units_are_assumed_weekly():
    text = "Base: $40/hr\nHousing: $1,200\nMeals: $300\n36 hours guaranteed\n12 weeks"
    contract = parse_contract(text)
    assert contract.housing_stipend == 1200.0
    assert contract.meal_stipend == 300.0
    assert "Housing stipend had no unit; assumed weekly." in contract.notes
    assert "Meal stipend had no unit; assumed weekly." in contract.notes


def test_zero_stipend_is_not_missing():
    text = "Base rate: $40/hr\nHousing stipend: $0/week\nMeal stipend: $0/week\n36 hours guaranteed\n13 weeks"
    contract = parse_contract(text)
    assert contract.housing_stipend == 0.0
    assert contract.meal_stipend == 0.0
    assert "housing stipend" not in contract.missing_terms()
    assert "meal stipend" not in contract.missing_terms()


def test_parses_overtime_multiplier_and_time_and_a_half():
    text = "Base: $40/hr\nOT: 1.5x\n36 hours guaranteed\n13 weeks"
    contract = parse_contract(text)
    assert contract.overtime_multiplier == 1.5

    text = "Base: $40/hr\nOvertime is time and a half\n36 hours guaranteed\n13 weeks"
    contract = parse_contract(text)
    assert contract.overtime_multiplier == 1.5


def test_flags_missing_terms():
    text = "Base: $40/hr\n13 weeks"
    contract = parse_contract(text)
    assert contract.missing_terms() == [
        "housing stipend",
        "meal stipend",
        "guaranteed hours",
        "overtime rate",
    ]


def test_parses_stated_weekly_gross():
    text = (
        "Base: $45/hr, 36 hours guaranteed, housing $1,400/wk, meals $350/wk, "
        "13 weeks, weekly gross quoted at $3,000."
    )
    contract = parse_contract(text)
    assert contract.stated_weekly_gross == 3000.0


def test_falls_back_to_supplied_name():
    contract = parse_contract("Base: $40/hr\n36 hours guaranteed\n13 weeks", "Night offer")
    assert contract.name == "Night offer"


def test_empty_source_raises():
    with pytest.raises(ParseError, match="empty"):
        parse_contract("   ")


def test_source_without_terms_raises():
    with pytest.raises(ParseError, match="No contract terms"):
        parse_contract("Hi, are you available for a travel assignment?")
