import json

from travelpay.calculator import compare_contracts
from travelpay.models import Contract
from travelpay.render import render_json, render_markdown


def _comparison():
    return compare_contracts(
        [
            Contract(
                name="Riverbend | Main",
                base_rate=42.0,
                housing_stipend=1300.0,
                meal_stipend=350.0,
                overtime_rate=63.0,
                guaranteed_hours=36.0,
                contract_weeks=13.0,
            ),
            Contract(
                name="Summit Ridge",
                base_rate=38.0,
                housing_stipend=1900.0,
                meal_stipend=500.0,
                overtime_multiplier=1.5,
                guaranteed_hours=40.0,
                contract_weeks=13.0,
            ),
        ]
    )


def test_markdown_contains_table_ranking_and_disclaimer():
    markdown = render_markdown(_comparison())
    assert "# Travel Nurse Contract Comparison" in markdown
    assert "| Offer | Base rate |" in markdown
    assert "Riverbend \\| Main" in markdown
    assert "Highest scheduled weekly gross" in markdown
    assert "Not financial, tax, legal, or medical advice" in markdown
    assert "Guaranteed hours differ" in markdown


def test_markdown_lists_missing_terms():
    comparison = compare_contracts([Contract(name="Sparse", base_rate=50.0)])
    markdown = render_markdown(comparison)
    assert "## Missing terms" in markdown
    assert "**Sparse**: housing stipend, meal stipend, guaranteed hours, overtime rate, contract length" in markdown


def test_markdown_can_include_questions():
    markdown = render_markdown(_comparison(), questions="1. Ask about overtime.", question_source="fallback")
    assert "## Recruiter questions" in markdown
    assert "Drafted locally" in markdown
    assert "1. Ask about overtime." in markdown


def test_json_is_valid_and_complete():
    comparison = _comparison()
    payload = json.loads(render_json(comparison, questions="1. Ask.", question_source="llm"))
    assert payload["tool"] == "travelpay"
    assert payload["version"] == "0.1.0"
    assert "Not financial" in payload["disclaimer"]
    assert len(payload["offers"]) == 2
    assert payload["offers"][0]["name"] == "Riverbend | Main"
    assert payload["offers"][0]["normalized"]["weekly_gross"] == 3162.0
    assert payload["ranking"][0]["name"] == "Summit Ridge"
    assert payload["recruiter_questions"] == {"source": "llm", "text": "1. Ask."}
