# STATUS

## What was built

A local-first Python CLI, `travelpay`, for comparing travel nurse contract offers built from recruiter texts, plain-text files, directories of offers, or optional screenshot OCR.

- Parses base rate, housing and meal stipends, overtime rate or multiplier, guaranteed hours, contract length, and recruiter-quoted weekly gross.
- Normalizes weekly taxable pay, weekly stipends, scheduled weekly gross, effective hourly rate, and total contract value.
- Flags missing terms, stipend-unit assumptions, overtime mismatches, quoted-versus-calculated gross differences, and differing guaranteed hours across offers.
- Exports Markdown and JSON side-by-side comparisons.
- Optionally drafts plain-English recruiter questions through a configurable OpenAI-compatible endpoint (default Ollama) and falls back to built-in questions when the endpoint is unavailable.
- Includes an offline pytest suite, sample offers, README, MIT LICENSE, and Asdale Dynamics, LLC credit.

## Review pass

- Fixed the automated-review stub finding by replacing three pass-only exception bodies with documented exception initializers. The source now has no `pass` or ellipsis-only bodies.
- Added an OCR success-path test using mocked `pytesseract` and Pillow modules, so both the screenshot reader and its fallback error path are exercised offline.
- Fixed the daily-stipend conversion note so it says "daily" instead of "dayly," and added a daily-stipend regression test.
- Expanded the README with Ollama startup steps, a real sample table, troubleshooting guidance, exit codes, and clearer limits.
- Re-ran the editable install, CLI exports, question fallback, and full pytest suite.

## How to run it

```bash
python3 -m pip install -e .
travelpay compare examples/offer_a.txt examples/offer_b.txt examples/offer_c.txt
```

```bash
travelpay compare examples/offer_a.txt examples/offer_b.txt --markdown comparison.md --json comparison.json
```

```bash
travelpay compare --text "Facility: Pine Grove
Base: $40/hr
Housing: $1,200/week
Meals: $300/week
OT: $60/hr
36 hours guaranteed
13 weeks"
```

Optional local question drafting:

```bash
travelpay compare examples/offer_a.txt examples/offer_b.txt --draft-questions --questions-out questions.txt
```

Optional screenshot OCR requires the `ocr` extra plus the system tesseract binary:

```bash
python3 -m pip install -e '.[ocr]'
travelpay compare screenshot-a.png screenshot-b.jpg
```

Run the tests offline:

```bash
python3 -m pip install -e '.[test]'
python3 -m pytest
```

## Verification results

- Editable install into a temporary local virtual environment succeeded with `pip install --no-build-isolation -e .`.
- Console command `travelpay --version` returned `travelpay 0.1.0`.
- CLI comparison of the three sample offers produced the expected table, missing-term flags, stated-gross reconciliation, and ranking.
- Markdown and JSON exports were written and parsed successfully.
- Question drafting was verified against an intentionally unreachable endpoint; it returned the built-in fallback questions and emitted a clear stderr note.
- The screenshot OCR path passed a mocked offline test, and the missing-OCR-dependency path remained covered.
- `python3 -m pytest -q` passed: **45 passed**.
- No network calls are made by the test suite.

## Known gaps

- The parser handles common recruiter phrasing but not every possible format; unusual offers may need a small text edit before parsing.
- OCR accuracy depends on screenshot quality and the local tesseract installation. The automated OCR test uses mocked libraries so the suite stays offline; real screenshots still need tesseract installed.
- Normalization covers scheduled pay only. It does not model taxes, benefits, travel reimbursements, health insurance, housing costs, or bonus eligibility.
- Overtime is normalized separately but is not added to weekly gross because the tool does not assume overtime hours.
- The optional question drafter depends on an OpenAI-compatible endpoint; the built-in fallback is useful but less tailored than a local model.
- The tool is an informational comparison aid, not financial, tax, legal, or medical advice, and it does not recommend a contract.
