from __future__ import annotations

import json

from travelpay import DISCLAIMER, __version__
from travelpay.models import Comparison, NormalizedPay


def _money(value: float | None) -> str:
    if value is None:
        return "?"
    if value < 0:
        return f"-${abs(value):,.2f}"
    return f"${value:,.2f}"


def _number(value: float | None) -> str:
    if value is None:
        return "?"
    return f"{value:g}"


def _escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _offer_payload(result) -> dict:
    contract = result.contract
    pay: NormalizedPay = result.pay
    return {
        "name": contract.name,
        "terms": {
            "base_rate_per_hour": contract.base_rate,
            "housing_stipend_per_week": contract.housing_stipend,
            "meal_stipend_per_week": contract.meal_stipend,
            "overtime_rate_per_hour": contract.overtime_rate,
            "overtime_multiplier": contract.overtime_multiplier,
            "guaranteed_hours_per_week": contract.guaranteed_hours,
            "contract_weeks": contract.contract_weeks,
            "stated_weekly_gross": contract.stated_weekly_gross,
        },
        "normalized": {
            "weekly_taxable": pay.weekly_taxable,
            "weekly_stipends": pay.weekly_stipends,
            "weekly_gross": pay.weekly_gross,
            "effective_hourly": pay.effective_hourly,
            "contract_total": pay.contract_total,
            "overtime_rate_per_hour": pay.overtime_rate,
        },
        "missing_terms": pay.missing_terms,
        "warnings": pay.warnings,
    }


def render_json(
    comparison: Comparison,
    questions: str | None = None,
    question_source: str | None = None,
) -> str:
    payload = {
        "tool": "travelpay",
        "version": __version__,
        "disclaimer": DISCLAIMER,
        "offers": [_offer_payload(result) for result in comparison.results],
        "ranking": [
            {"name": result.contract.name, "weekly_gross": result.pay.weekly_gross}
            for result in comparison.ranking
        ],
        "notes": comparison.notes,
    }
    if questions:
        payload["recruiter_questions"] = {
            "source": question_source or "unknown",
            "text": questions,
        }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def render_markdown(
    comparison: Comparison,
    questions: str | None = None,
    question_source: str | None = None,
) -> str:
    lines = [
        "# Travel Nurse Contract Comparison",
        "",
        f"> {DISCLAIMER}",
        "",
        "## Side-by-side pay",
        "",
        "| Offer | Base rate | Housing/wk | Meals/wk | Stipends/wk | Guaranteed hrs | OT rate | Weeks | Weekly gross | Effective hourly | Contract total |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for result in comparison.results:
        contract = result.contract
        pay = result.pay
        lines.append(
            "| "
            + " | ".join(
                (
                    _escape(contract.name),
                    _money(contract.base_rate),
                    _money(contract.housing_stipend),
                    _money(contract.meal_stipend),
                    _money(pay.weekly_stipends),
                    _number(contract.guaranteed_hours),
                    _money(pay.overtime_rate),
                    _number(contract.contract_weeks),
                    _money(pay.weekly_gross),
                    _money(pay.effective_hourly),
                    _money(pay.contract_total),
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "Weekly gross is scheduled taxable pay plus both weekly stipends. "
            "It excludes overtime, bonuses, shift differentials, and reimbursements. "
            "A question mark means the term was not found in the source text.",
            "",
            "## Missing terms",
            "",
        ]
    )

    missing_lines = []
    for result in comparison.results:
        if result.pay.missing_terms:
            missing_lines.append(
                f"- **{_escape(result.contract.name)}**: {', '.join(result.pay.missing_terms)}"
            )
    if missing_lines:
        lines.extend(missing_lines)
    else:
        lines.append("All tracked terms are present for every offer.")

    warning_lines = []
    for result in comparison.results:
        for warning in result.pay.warnings:
            warning_lines.append(f"- **{_escape(result.contract.name)}**: {_escape(warning)}")
    if warning_lines:
        lines.extend(["", "## Flags and notes", ""])
        lines.extend(warning_lines)

    if comparison.ranking:
        best = comparison.ranking[0]
        lines.extend(
            [
                "",
                "## Highest scheduled weekly gross",
                "",
                f"**{_escape(best.contract.name)}** at {_money(best.pay.weekly_gross)} per week "
                "before overtime, bonuses, and taxes.",
            ]
        )
        if len(comparison.ranking) > 1:
            lines.append("")
            for position, result in enumerate(comparison.ranking, start=1):
                lines.append(
                    f"{position}. **{_escape(result.contract.name)}** - "
                    f"{_money(result.pay.weekly_gross)} weekly gross"
                )

    if comparison.notes:
        lines.extend(["", "## Comparison notes", ""])
        lines.extend(f"- {_escape(note)}" for note in comparison.notes)

    if questions:
        lines.extend(["", "## Recruiter questions", ""])
        if question_source == "fallback":
            lines.append(
                "_Drafted locally because the configured OpenAI-compatible endpoint was unavailable._"
            )
        else:
            lines.append("_Drafted with the configured OpenAI-compatible endpoint._")
        lines.extend(["", questions])

    lines.append("")
    return "\n".join(lines)
