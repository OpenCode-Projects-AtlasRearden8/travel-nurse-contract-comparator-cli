import json

import travelpay.questions as questions
from travelpay.calculator import compare_contracts
from travelpay.models import Contract


def _comparison():
    return compare_contracts(
        [
            Contract(
                name="Complete",
                base_rate=42.0,
                housing_stipend=1300.0,
                meal_stipend=350.0,
                overtime_rate=63.0,
                guaranteed_hours=36.0,
                contract_weeks=13.0,
            ),
            Contract(
                name="Sparse",
                base_rate=45.0,
                guaranteed_hours=36.0,
                contract_weeks=13.0,
            ),
            Contract(
                name="Quoted",
                base_rate=45.0,
                housing_stipend=1400.0,
                meal_stipend=350.0,
                overtime_rate=67.5,
                guaranteed_hours=36.0,
                contract_weeks=13.0,
                stated_weekly_gross=3000.0,
            ),
        ]
    )


def test_endpoint_url_normalization():
    assert (
        questions._endpoint_url("http://localhost:11434")
        == "http://localhost:11434/v1/chat/completions"
    )
    assert (
        questions._endpoint_url("http://localhost:11434/v1")
        == "http://localhost:11434/v1/chat/completions"
    )
    full = "http://localhost:11434/v1/chat/completions"
    assert questions._endpoint_url(full) == full


def test_build_prompt_contains_offer_terms_and_boundaries():
    prompt = questions.build_prompt(_comparison())
    assert "Complete" in prompt
    assert "Sparse" in prompt
    assert "Missing terms: housing stipend, meal stipend, overtime rate" in prompt
    assert "Do not give financial, tax, legal, or medical advice." in prompt


def test_local_questions_cover_missing_terms_and_mismatch():
    text = questions.local_questions(_comparison())
    assert "weekly housing stipend" in text
    assert "overtime rate or multiplier" in text
    assert "reconcile the quoted $3,000.00 weekly gross" in text
    assert "Guaranteed hours differ" not in text
    assert "1. " in text


def test_local_questions_are_numbered_and_deduplicated():
    text = questions.local_questions(_comparison())
    lines = text.splitlines()
    assert lines[0].startswith("1. ")
    assert len(lines) == len(set(lines))
    assert all(line.split(". ", 1)[0].isdigit() for line in lines)


def test_draft_questions_falls_back_when_endpoint_fails(monkeypatch):
    def boom(request, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(questions.urllib.request, "urlopen", boom)
    result = questions.draft_questions(_comparison(), endpoint="http://127.0.0.1:1", timeout=0.01)
    assert result.source == "fallback"
    assert "OSError" in result.detail
    assert "1. " in result.text


def test_draft_questions_parses_openai_response(monkeypatch):
    body = {
        "choices": [
            {
                "message": {
                    "content": "1. What is the overtime rate?\n2. Are stipends paid weekly?"
                }
            }
        ]
    }

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(body).encode("utf-8")

    monkeypatch.setattr(
        questions.urllib.request,
        "urlopen",
        lambda request, timeout: FakeResponse(),
    )
    result = questions.draft_questions(_comparison(), endpoint="http://localhost:11434", model="test-model")
    assert result.source == "llm"
    assert result.text.startswith("1. What is the overtime rate?")
