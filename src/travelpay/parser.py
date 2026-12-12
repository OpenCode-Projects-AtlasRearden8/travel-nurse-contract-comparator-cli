from __future__ import annotations

import re

from travelpay.models import Contract


class ParseError(ValueError):
    """Raised when contract text cannot be parsed into usable terms."""

    def __init__(self, message: str = "Could not parse contract terms.") -> None:
        super().__init__(message)


_MONEY = r"([0-9][0-9,]*(?:\.[0-9]+)?)"
_UNIT = r"(weeks?|wks?|months?|mo|days?|diem|weekly|monthly|daily)"


def _to_float(raw: str) -> float:
    return float(raw.replace(",", ""))


def _unit_factor(unit: str | None) -> tuple[float, str | None]:
    if not unit:
        return 1.0, None
    value = unit.lower()
    if value.startswith("week") or value.startswith("wk"):
        return 1.0, "week"
    if value.startswith("month") or value == "mo":
        return 12 / 52, "month"
    if value.startswith("day") or value.startswith("daily") or value == "diem":
        return 7.0, "day"
    return 1.0, None


def _amount_after(text: str, keywords: str) -> tuple[float | None, str | None]:
    pattern = re.compile(
        rf"(?:{keywords})(?:\s+(?:stipend|allowance|reimbursement|pay|per\s+diem))?"
        rf"[ \t]*(?:is|of|:|=|-)?[ \t]*\$?[ \t]*{_MONEY}"
        rf"(?:[ \t]*(?:/|per[ \t]+)?{_UNIT})?",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None, None
    return _to_float(match.group(1)), match.group(2)


def _amount_before(text: str, keywords: str) -> tuple[float | None, str | None]:
    pattern = re.compile(
        rf"\$[ \t]*{_MONEY}"
        rf"(?:[ \t]*(?:/|per[ \t]+)?{_UNIT})?"
        rf"[ \t]*(?:for[ \t]+)?(?:{keywords})\b",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    if not match:
        return None, None
    return _to_float(match.group(1)), match.group(2)


def _parse_stipend(text: str, keywords: str, label: str) -> tuple[float | None, list[str]]:
    amount, unit = _amount_after(text, keywords)
    if amount is None:
        amount, unit = _amount_before(text, keywords)
    if amount is None:
        return None, []

    factor, normalized_unit = _unit_factor(unit)
    notes: list[str] = []
    if normalized_unit is None:
        notes.append(f"{label} stipend had no unit; assumed weekly.")
    elif normalized_unit != "week":
        unit_label = {"month": "monthly", "day": "daily"}.get(normalized_unit, normalized_unit)
        notes.append(f"{label} stipend converted from {unit_label} to weekly.")
    return round(amount * factor, 2), notes


def _parse_base_rate(text: str) -> float | None:
    labeled = re.compile(
        r"\b(?:base(?:\s+(?:rate|pay))?|hourly(?:\s+(?:rate|pay))?|"
        r"taxable(?:\s+(?:rate|pay))?|regular\s+(?:rate|pay))"
        rf"[ \t]*(?:is|of|:|=|-)?[ \t]*\$?[ \t]*{_MONEY}"
        r"(?:[ \t]*(?:/|per[ \t]+)?(?:hr|hour)s?\b|[ \t]*an?[ \t]+hour\b)?",
        re.IGNORECASE,
    )
    match = labeled.search(text)
    if match:
        return _to_float(match.group(1))

    amount_first = re.search(
        rf"\$[ \t]*{_MONEY}[ \t]*(?:/|per[ \t]+)[ \t]*(?:hr|hour)s?[ \t]*"
        r"(?:base|taxable|regular)\b",
        text,
        re.IGNORECASE,
    )
    if amount_first:
        return _to_float(amount_first.group(1))

    hourly = re.compile(
        rf"\$[ \t]*{_MONEY}[ \t]*(?:/|per[ \t]+)[ \t]*(?:hr|hour)s?\b",
        re.IGNORECASE,
    )
    for match in hourly.finditer(text):
        before = text[max(0, match.start() - 30) : match.start()].lower()
        if re.search(r"\b(?:ot|overtime|blended|gross|charge|bill)\b", before):
            continue
        return _to_float(match.group(1))
    return None


def _parse_overtime(text: str) -> tuple[float | None, float | None, list[str]]:
    notes: list[str] = []
    rate = None
    multiplier = None

    rate_match = re.search(
        r"(?:overtime|\bot\b)[ \t]*(?:rate|pay|hourly)?[ \t]*(?:is|of|:|=|-)?[ \t]*\$[ \t]*"
        + _MONEY
        + r"(?:[ \t]*(?:/|per[ \t]+)?(?:hr|hour)s?\b)?",
        text,
        re.IGNORECASE,
    )
    if rate_match:
        rate = _to_float(rate_match.group(1))

    multiplier_match = re.search(
        r"(?:overtime|\bot\b)[^\n]{0,40}?([0-9]+(?:\.[0-9]+)?)[ \t]*[x×]",
        text,
        re.IGNORECASE,
    )
    if multiplier_match:
        multiplier = _to_float(multiplier_match.group(1))
    elif re.search(r"(?:overtime|\bot\b)[^\n]{0,40}?time\s+and\s+a\s+half", text, re.IGNORECASE):
        multiplier = 1.5

    if multiplier is not None:
        notes.append(f"Overtime multiplier {multiplier:g}x recorded.")
    return rate, multiplier, notes


def _parse_guaranteed_hours(text: str) -> tuple[float | None, list[str]]:
    notes: list[str] = []
    patterns = (
        r"(?:guaranteed(?:\s+hours?)?|hours?\s+guaranteed)"
        r"[ \t]*(?:is|of|:|=|-)?[ \t]*([0-9]+(?:\.[0-9]+)?)"
        r"[ \t]*(?:hrs?|hours?)?[ \t]*(?:/|per[ \t]+)?[ \t]*(?:week|wk)?",
        r"([0-9]+(?:\.[0-9]+)?)[ \t]*(?:hrs?|hours?)"
        r"[ \t]*(?:/|per[ \t]+)?[ \t]*(?:week|wk)?[^\n]{0,20}?guaranteed",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return _to_float(match.group(1)), notes

    shift_match = re.search(
        r"\b([1-7])[ \t]*(?:x|×)[ \t]*(8|10|12|16)\b",
        text,
        re.IGNORECASE,
    )
    if shift_match:
        hours = float(int(shift_match.group(1)) * int(shift_match.group(2)))
        notes.append(
            f"Interpreted {shift_match.group(1)}x{shift_match.group(2)} as {hours:g} scheduled hours per week."
        )
        return hours, notes

    spelled_shift = re.search(
        r"\b([1-7])[ \t]+(?:x[ \t]*)?(8|10|12|16)[-\s]*(?:hour|hr)s?[ \t]+shifts?\b",
        text,
        re.IGNORECASE,
    )
    if spelled_shift:
        hours = float(int(spelled_shift.group(1)) * int(spelled_shift.group(2)))
        notes.append(
            f"Interpreted {spelled_shift.group(1)} shifts of {spelled_shift.group(2)} hours as {hours:g} hours per week."
        )
        return hours, notes

    return None, notes


def _parse_contract_weeks(text: str) -> float | None:
    labeled = re.search(
        r"(?:contract|assignment)[ \t]*(?:length|duration)?[ \t]*(?:is|of|:|=|-)?[ \t]*"
        r"([0-9]+(?:\.[0-9]+)?)[ \t]*(?:weeks?|wks?)\b",
        text,
        re.IGNORECASE,
    )
    if labeled:
        return _to_float(labeled.group(1))

    hyphenated = re.search(
        r"\b([0-9]{1,2}(?:\.[0-9]+)?)[ \t]*-[ \t]*(?:weeks?|wks?)\b",
        text,
        re.IGNORECASE,
    )
    if hyphenated:
        return _to_float(hyphenated.group(1))

    generic = re.search(
        r"\b([0-9]{1,2}(?:\.[0-9]+)?)[ \t]+(?:weeks?|wks?)\b",
        text,
        re.IGNORECASE,
    )
    if generic:
        return _to_float(generic.group(1))
    return None


def _parse_stated_gross(text: str) -> float | None:
    patterns = (
        r"(?:weekly\s+(?:gross|pay)|gross\s+(?:weekly\s+)?pay|weekly\s+blended)"
        rf"[^\n$]{{0,40}}?\$[ \t]*{_MONEY}",
        rf"\$[ \t]*{_MONEY}[^\n]{{0,20}}?(?:weekly\s+gross|gross\s+weekly)",
    )
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return _to_float(match.group(1))
    return None


def _parse_name(text: str, fallback: str) -> str:
    match = re.search(
        r"(?im)^[ \t]*(?:facility|hospital|agency|assignment|client|offer)[ \t]*[:\-][ \t]*(.+?)[ \t]*$",
        text,
    )
    if match:
        candidate = match.group(1).strip(" .;-")
        if candidate:
            return candidate
    return fallback


def parse_contract(text: str, fallback_name: str = "Offer") -> Contract:
    if not text or not text.strip():
        raise ParseError("The source is empty.")

    name = _parse_name(text, fallback_name)
    notes: list[str] = []

    base_rate = _parse_base_rate(text)

    housing, housing_notes = _parse_stipend(text, r"housing|housing\s+allowance", "Housing")
    meal, meal_notes = _parse_stipend(text, r"meals?|food(?:\s+stipend)?", "Meal")
    notes.extend(housing_notes)
    notes.extend(meal_notes)

    overtime_rate, overtime_multiplier, overtime_notes = _parse_overtime(text)
    notes.extend(overtime_notes)

    guaranteed_hours, hours_notes = _parse_guaranteed_hours(text)
    notes.extend(hours_notes)

    contract_weeks = _parse_contract_weeks(text)
    stated_weekly_gross = _parse_stated_gross(text)

    contract = Contract(
        name=name,
        base_rate=base_rate,
        housing_stipend=housing,
        meal_stipend=meal,
        overtime_rate=overtime_rate,
        overtime_multiplier=overtime_multiplier,
        guaranteed_hours=guaranteed_hours,
        contract_weeks=contract_weeks,
        stated_weekly_gross=stated_weekly_gross,
        notes=notes,
    )

    if not contract.has_pay_terms():
        raise ParseError(
            "No contract terms were recognized. Add labels such as 'Base rate: $45/hr', "
            "'Housing stipend: $1,400/week', or 'Contract length: 13 weeks'."
        )
    return contract
