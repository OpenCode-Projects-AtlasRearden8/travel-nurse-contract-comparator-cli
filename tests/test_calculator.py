from travelpay.calculator import compare_contracts, normalize_contract
from travelpay.models import Contract


def test_normalizes_full_contract():
    contract = Contract(
        name="Complete",
        base_rate=42.0,
        housing_stipend=1300.0,
        meal_stipend=350.0,
        overtime_rate=63.0,
        guaranteed_hours=36.0,
        contract_weeks=13.0,
    )
    pay = normalize_contract(contract)
    assert pay.weekly_taxable == 1512.0
    assert pay.weekly_stipends == 1650.0
    assert pay.weekly_gross == 3162.0
    assert pay.effective_hourly == 87.83
    assert pay.contract_total == 41106.0
    assert pay.overtime_rate == 63.0
    assert pay.missing_terms == []


def test_derives_overtime_rate_from_multiplier():
    contract = Contract(
        name="OT multiplier",
        base_rate=38.0,
        housing_stipend=1900.0,
        meal_stipend=500.0,
        overtime_multiplier=1.5,
        guaranteed_hours=40.0,
        contract_weeks=13.0,
    )
    pay = normalize_contract(contract)
    assert pay.overtime_rate == 57.0
    assert pay.weekly_gross == 3920.0


def test_partial_stipends_do_not_produce_a_fake_gross():
    contract = Contract(
        name="Partial",
        base_rate=40.0,
        housing_stipend=1400.0,
        guaranteed_hours=36.0,
        contract_weeks=13.0,
    )
    pay = normalize_contract(contract)
    assert pay.weekly_taxable == 1440.0
    assert pay.weekly_stipends is None
    assert pay.weekly_gross is None
    assert pay.contract_total is None
    assert "Weekly stipend total is unavailable because one stipend term is missing." in pay.warnings


def test_flags_stated_gross_mismatch():
    contract = Contract(
        name="Quoted",
        base_rate=45.0,
        housing_stipend=1400.0,
        meal_stipend=350.0,
        guaranteed_hours=36.0,
        contract_weeks=13.0,
        stated_weekly_gross=3000.0,
    )
    pay = normalize_contract(contract)
    assert pay.weekly_gross == 3370.0
    assert any(
        "Recruiter quoted $3,000.00 weekly gross" in warning
        and "calculated scheduled gross is $3,370.00" in warning
        and "-$370.00" in warning
        for warning in pay.warnings
    )


def test_flags_overtime_rate_multiplier_mismatch():
    contract = Contract(
        name="OT mismatch",
        base_rate=40.0,
        housing_stipend=1000.0,
        meal_stipend=300.0,
        overtime_rate=70.0,
        overtime_multiplier=1.5,
        guaranteed_hours=36.0,
        contract_weeks=13.0,
    )
    pay = normalize_contract(contract)
    assert any("does not match base rate times 1.5x" in warning for warning in pay.warnings)


def test_zero_guaranteed_hours_warns():
    contract = Contract(
        name="No guarantee",
        base_rate=40.0,
        housing_stipend=1000.0,
        meal_stipend=300.0,
        guaranteed_hours=0.0,
        contract_weeks=13.0,
    )
    pay = normalize_contract(contract)
    assert pay.weekly_taxable is None
    assert any("greater than zero" in warning for warning in pay.warnings)


def test_compare_ranks_complete_offers_and_notes_hour_differences():
    lower = Contract(
        name="Lower",
        base_rate=42.0,
        housing_stipend=1300.0,
        meal_stipend=350.0,
        overtime_rate=63.0,
        guaranteed_hours=36.0,
        contract_weeks=13.0,
    )
    higher = Contract(
        name="Higher",
        base_rate=38.0,
        housing_stipend=1900.0,
        meal_stipend=500.0,
        overtime_multiplier=1.5,
        guaranteed_hours=40.0,
        contract_weeks=13.0,
    )
    incomplete = Contract(name="Incomplete", base_rate=50.0)

    comparison = compare_contracts([lower, higher, incomplete])
    assert [result.contract.name for result in comparison.ranking] == ["Higher", "Lower"]
    assert any("Guaranteed hours differ" in note for note in comparison.notes)


def test_compare_notes_when_nothing_is_calculable():
    comparison = compare_contracts([Contract(name="Empty", base_rate=50.0)])
    assert comparison.ranking == []
    assert any("No offer has enough terms" in note for note in comparison.notes)
