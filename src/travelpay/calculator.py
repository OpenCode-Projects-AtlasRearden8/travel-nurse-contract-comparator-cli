from __future__ import annotations

from travelpay.models import Comparison, Contract, NormalizedPay, OfferResult


def _money(value: float) -> str:
    if value < 0:
        return f"-${abs(value):,.2f}"
    return f"${value:,.2f}"


def normalize_contract(contract: Contract) -> NormalizedPay:
    missing = contract.missing_terms()
    warnings = list(contract.notes)

    overtime_rate: float | None = None
    if contract.overtime_rate is not None:
        overtime_rate = contract.overtime_rate
    elif contract.overtime_multiplier is not None and contract.base_rate is not None:
        overtime_rate = round(contract.base_rate * contract.overtime_multiplier, 2)
    elif contract.overtime_multiplier is not None and contract.base_rate is None:
        warnings.append("Overtime multiplier is present, but the base rate is missing.")

    if (
        contract.overtime_rate is not None
        and contract.overtime_multiplier is not None
        and contract.base_rate is not None
    ):
        expected = round(contract.base_rate * contract.overtime_multiplier, 2)
        if abs(contract.overtime_rate - expected) > 1.0:
            warnings.append(
                f"Stated overtime rate {_money(contract.overtime_rate)}/hr does not match "
                f"base rate times {contract.overtime_multiplier:g}x ({_money(expected)}/hr)."
            )

    hours = contract.guaranteed_hours
    weekly_taxable: float | None = None
    if contract.base_rate is not None and hours is not None and hours > 0:
        weekly_taxable = round(contract.base_rate * hours, 2)
    elif hours is not None and hours <= 0:
        warnings.append("Guaranteed hours must be greater than zero to compare weekly pay.")

    weekly_stipends: float | None = None
    if contract.housing_stipend is not None and contract.meal_stipend is not None:
        weekly_stipends = round(contract.housing_stipend + contract.meal_stipend, 2)
    elif contract.housing_stipend is not None or contract.meal_stipend is not None:
        warnings.append("Weekly stipend total is unavailable because one stipend term is missing.")

    weekly_gross: float | None = None
    if weekly_taxable is not None and weekly_stipends is not None:
        weekly_gross = round(weekly_taxable + weekly_stipends, 2)

    effective_hourly: float | None = None
    if weekly_gross is not None and hours is not None and hours > 0:
        effective_hourly = round(weekly_gross / hours, 2)

    contract_total: float | None = None
    if weekly_gross is not None and contract.contract_weeks is not None:
        contract_total = round(weekly_gross * contract.contract_weeks, 2)

    if contract.stated_weekly_gross is not None:
        if weekly_gross is None:
            warnings.append(
                f"Recruiter quoted a weekly gross of {_money(contract.stated_weekly_gross)}, "
                "but the supplied terms are not complete enough to verify it."
            )
        else:
            difference = round(contract.stated_weekly_gross - weekly_gross, 2)
            if abs(difference) > 25:
                warnings.append(
                    f"Recruiter quoted {_money(contract.stated_weekly_gross)} weekly gross; "
                    f"calculated scheduled gross is {_money(weekly_gross)} "
                    f"(difference {_money(difference)}). Ask what is included."
                )

    return NormalizedPay(
        weekly_taxable=weekly_taxable,
        weekly_stipends=weekly_stipends,
        weekly_gross=weekly_gross,
        effective_hourly=effective_hourly,
        contract_total=contract_total,
        overtime_rate=overtime_rate,
        missing_terms=missing,
        warnings=warnings,
    )


def compare_contracts(contracts: list[Contract]) -> Comparison:
    results = [OfferResult(contract=contract, pay=normalize_contract(contract)) for contract in contracts]
    ranking = sorted(
        (result for result in results if result.pay.weekly_gross is not None),
        key=lambda result: result.pay.weekly_gross or 0.0,
        reverse=True,
    )

    notes: list[str] = []
    guarantees = {
        result.contract.guaranteed_hours
        for result in results
        if result.contract.guaranteed_hours is not None
    }
    if len(guarantees) > 1:
        values = ", ".join(f"{value:g}" for value in sorted(guarantees))
        notes.append(
            f"Guaranteed hours differ across offers ({values} hrs/week). "
            "Normalize to the same hours before treating weekly gross as apples-to-apples."
        )

    if not ranking:
        notes.append(
            "No offer has enough terms to calculate weekly gross. "
            "Check the missing-term list before comparing offers."
        )

    if any(result.contract.stated_weekly_gross is not None for result in results):
        notes.append(
            "Some offers include a recruiter-quoted weekly gross. "
            "Quoted figures can include bonuses or assumptions that are not listed."
        )

    return Comparison(results=results, ranking=ranking, notes=notes)
