from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass

from travelpay import DISCLAIMER
from travelpay.models import Comparison


DEFAULT_ENDPOINT = "http://localhost:11434/v1/chat/completions"
DEFAULT_MODEL = "llama3.2"
DEFAULT_TIMEOUT = 20.0


@dataclass
class QuestionsResult:
    text: str
    source: str
    detail: str = ""


def _endpoint_url(raw: str) -> str:
    url = raw.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if url.endswith("/v1"):
        return f"{url}/chat/completions"
    if not url:
        return DEFAULT_ENDPOINT
    return f"{url}/v1/chat/completions"


def _offer_lines(comparison: Comparison) -> list[str]:
    lines = []
    for result in comparison.results:
        contract = result.contract
        pay = result.pay
        fields = [
            f"Name: {contract.name}",
            f"Base rate: {contract.base_rate if contract.base_rate is not None else 'missing'}",
            f"Housing stipend weekly: {contract.housing_stipend if contract.housing_stipend is not None else 'missing'}",
            f"Meal stipend weekly: {contract.meal_stipend if contract.meal_stipend is not None else 'missing'}",
            f"Guaranteed hours: {contract.guaranteed_hours if contract.guaranteed_hours is not None else 'missing'}",
            f"Overtime rate: {pay.overtime_rate if pay.overtime_rate is not None else 'missing'}",
            f"Contract weeks: {contract.contract_weeks if contract.contract_weeks is not None else 'missing'}",
            f"Weekly gross: {pay.weekly_gross if pay.weekly_gross is not None else 'missing'}",
            f"Missing terms: {', '.join(pay.missing_terms) if pay.missing_terms else 'none'}",
        ]
        lines.append("- " + "; ".join(fields))
    return lines


def build_prompt(comparison: Comparison) -> str:
    return (
        "You help travel nurses ask clear, plain-English questions about competing contract offers. "
        "Use only the terms below. Write 6 to 9 short questions the nurse can send to recruiters. "
        "Focus on missing terms, ambiguous stipend payments, and apples-to-apples comparisons. "
        f"Do not give financial, tax, legal, or medical advice. {DISCLAIMER}\n\n"
        "Offers:\n"
        + "\n".join(_offer_lines(comparison))
    )


def _local_questions(comparison: Comparison) -> list[str]:
    questions: list[str] = []
    missing = {term for result in comparison.results for term in result.pay.missing_terms}

    templates = {
        "base rate": "What is the exact taxable base hourly rate for the whole contract?",
        "housing stipend": "What is the weekly housing stipend, and is it paid every week of the contract?",
        "meal stipend": "What is the weekly meal stipend, and is it paid every week of the contract?",
        "guaranteed hours": "How many hours per week are guaranteed in writing, and what happens during low census?",
        "overtime rate": "What is the overtime rate or multiplier, and after how many hours does it start?",
        "contract length": "What are the exact start and end dates and the total number of contract weeks?",
    }
    for term in (
        "base rate",
        "housing stipend",
        "meal stipend",
        "guaranteed hours",
        "overtime rate",
        "contract length",
    ):
        if term in missing:
            questions.append(templates[term])

    for result in comparison.results:
        contract = result.contract
        pay = result.pay
        if (
            contract.stated_weekly_gross is not None
            and pay.weekly_gross is not None
            and abs(contract.stated_weekly_gross - pay.weekly_gross) > 25
        ):
            questions.append(
                f"For {contract.name}, can you reconcile the quoted "
                f"${contract.stated_weekly_gross:,.2f} weekly gross with the "
                f"${pay.weekly_gross:,.2f} weekly gross from the listed terms?"
            )

    if any("Guaranteed hours differ" in note for note in comparison.notes):
        questions.append(
            "Can you quote every offer at the same guaranteed hours per week so the weekly gross figures compare fairly?"
        )

    questions.extend(
        [
            "Are the stipends guaranteed for orientation, low-census weeks, and time off?",
            "Which bonuses, shift differentials, or reimbursements are not included in the quoted weekly gross?",
            "What are the cancellation and floating policies, and how would each affect guaranteed pay?",
            "Can you send the full pay package and contract in writing before I decide?",
        ]
    )

    deduped: list[str] = []
    for question in questions:
        if question not in deduped:
            deduped.append(question)
    return deduped


def local_questions(comparison: Comparison) -> str:
    return "\n".join(
        f"{position}. {question}" for position, question in enumerate(_local_questions(comparison), start=1)
    )


def _extract_content(payload: dict) -> str:
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
    message = payload.get("message") or {}
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    raise ValueError("The endpoint response did not contain message content.")


def draft_questions(
    comparison: Comparison,
    endpoint: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> QuestionsResult:
    endpoint_value = endpoint or os.environ.get("TRAVELPAY_LLM_URL") or DEFAULT_ENDPOINT
    model_value = model or os.environ.get("TRAVELPAY_LLM_MODEL") or DEFAULT_MODEL
    key_value = api_key or os.environ.get("TRAVELPAY_LLM_API_KEY")

    payload = {
        "model": model_value,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You write concise, respectful questions for travel nurse recruiters. "
                    "Never provide financial, tax, legal, or medical advice."
                ),
            },
            {"role": "user", "content": build_prompt(comparison)},
        ],
        "temperature": 0.2,
        "stream": False,
    }
    headers = {"Content-Type": "application/json"}
    if key_value:
        headers["Authorization"] = f"Bearer {key_value}"

    request = urllib.request.Request(
        _endpoint_url(endpoint_value),
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
        content = _extract_content(json.loads(body))
        return QuestionsResult(text=content, source="llm")
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}"
        return QuestionsResult(text=local_questions(comparison), source="fallback", detail=detail)
