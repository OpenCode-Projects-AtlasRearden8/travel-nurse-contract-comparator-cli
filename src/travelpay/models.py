from __future__ import annotations

from dataclasses import dataclass, field


TERM_ORDER = (
    "base rate",
    "housing stipend",
    "meal stipend",
    "guaranteed hours",
    "overtime rate",
    "contract length",
)


@dataclass
class Contract:
    name: str
    base_rate: float | None = None
    housing_stipend: float | None = None
    meal_stipend: float | None = None
    overtime_rate: float | None = None
    overtime_multiplier: float | None = None
    guaranteed_hours: float | None = None
    contract_weeks: float | None = None
    stated_weekly_gross: float | None = None
    notes: list[str] = field(default_factory=list)

    def has_pay_terms(self) -> bool:
        return any(
            value is not None
            for value in (
                self.base_rate,
                self.housing_stipend,
                self.meal_stipend,
                self.overtime_rate,
                self.overtime_multiplier,
                self.guaranteed_hours,
                self.contract_weeks,
                self.stated_weekly_gross,
            )
        )

    def missing_terms(self) -> list[str]:
        missing: list[str] = []
        if self.base_rate is None:
            missing.append("base rate")
        if self.housing_stipend is None:
            missing.append("housing stipend")
        if self.meal_stipend is None:
            missing.append("meal stipend")
        if self.guaranteed_hours is None:
            missing.append("guaranteed hours")
        if self.overtime_rate is None and self.overtime_multiplier is None:
            missing.append("overtime rate")
        if self.contract_weeks is None:
            missing.append("contract length")
        return missing


@dataclass
class NormalizedPay:
    weekly_taxable: float | None
    weekly_stipends: float | None
    weekly_gross: float | None
    effective_hourly: float | None
    contract_total: float | None
    overtime_rate: float | None
    missing_terms: list[str]
    warnings: list[str]


@dataclass
class OfferResult:
    contract: Contract
    pay: NormalizedPay


@dataclass
class Comparison:
    results: list[OfferResult]
    ranking: list[OfferResult]
    notes: list[str]
