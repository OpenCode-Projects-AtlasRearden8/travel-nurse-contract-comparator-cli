import json
from pathlib import Path

from travelpay.cli import main
from travelpay.questions import QuestionsResult


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
COMPLETE_OFFER = """Facility: CLI Offer
Base: $40/hr
Housing: $1,200/week
Meals: $300/week
OT: $60/hr
36 hours guaranteed
13 weeks
"""


def test_cli_prints_markdown_for_inline_text(capsys):
    code = main(["compare", "--text", COMPLETE_OFFER])
    captured = capsys.readouterr()
    assert code == 0
    assert "# Travel Nurse Contract Comparison" in captured.out
    assert "CLI Offer" in captured.out
    assert "$2,940.00" in captured.out
    assert captured.err == ""


def test_cli_writes_markdown_and_json(tmp_path, capsys):
    markdown_path = tmp_path / "nested" / "comparison.md"
    json_path = tmp_path / "nested" / "comparison.json"
    code = main(
        [
            "compare",
            str(EXAMPLES / "offer_a.txt"),
            str(EXAMPLES / "offer_b.txt"),
            "--markdown",
            str(markdown_path),
            "--json",
            str(json_path),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert markdown_path.exists()
    assert json_path.exists()
    assert "Wrote Markdown comparison" in captured.out
    assert "Wrote JSON comparison" in captured.out

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(payload["offers"]) == 2
    assert payload["ranking"][0]["name"] == "Summit Ridge Staffing"
    assert "Not financial" in markdown_path.read_text(encoding="utf-8")


def test_cli_accepts_directory_source(capsys):
    code = main(["compare", str(EXAMPLES)])
    captured = capsys.readouterr()
    assert code == 0
    assert "Riverbend Medical Center" in captured.out
    assert "Coastal Contract" in captured.out


def test_cli_requires_a_source(capsys):
    code = main(["compare"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Provide at least one source" in captured.err


def test_cli_reports_unrecognized_source(tmp_path, capsys):
    path = tmp_path / "chat.txt"
    path.write_text("Hello, are you available?", encoding="utf-8")
    code = main(["compare", str(path)])
    captured = capsys.readouterr()
    assert code == 2
    assert "No contract terms were recognized" in captured.err


def test_cli_drafts_questions_with_fallback(monkeypatch, tmp_path, capsys):
    questions_path = tmp_path / "questions.txt"
    calls = {}

    def fake_draft(comparison, endpoint=None, model=None, timeout=20.0):
        calls["endpoint"] = endpoint
        return QuestionsResult(text="1. Test question?", source="fallback", detail="mock failure")

    monkeypatch.setattr("travelpay.cli.draft_questions", fake_draft)
    code = main(
        [
            "compare",
            "--text",
            COMPLETE_OFFER,
            "--draft-questions",
            "--questions-out",
            str(questions_path),
            "--llm-url",
            "http://localhost:9999/v1",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert calls["endpoint"] == "http://localhost:9999/v1"
    assert questions_path.read_text(encoding="utf-8") == "1. Test question?\n"
    assert "## Recruiter questions" in captured.out
    assert "LLM endpoint unavailable" in captured.err


def test_cli_questions_out_implies_draft(monkeypatch, tmp_path):
    called = {"count": 0}

    def fake_draft(comparison, endpoint=None, model=None, timeout=20.0):
        called["count"] += 1
        return QuestionsResult(text="1. Question?", source="llm")

    monkeypatch.setattr("travelpay.cli.draft_questions", fake_draft)
    code = main(
        [
            "compare",
            "--text",
            COMPLETE_OFFER,
            "--questions-out",
            str(tmp_path / "questions.txt"),
        ]
    )
    assert code == 0
    assert called["count"] == 1


def test_cli_makes_duplicate_names_unique(capsys):
    code = main(["compare", "--text", COMPLETE_OFFER, "--text", COMPLETE_OFFER])
    captured = capsys.readouterr()
    assert code == 0
    assert "CLI Offer (2)" in captured.out
