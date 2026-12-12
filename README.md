# Travel Nurse Contract Comparator

A local-first Python CLI for comparing competing travel nurse contract offers. Paste recruiter texts or point the tool at screenshots, and it normalizes scheduled weekly pay, flags missing terms, and exports a side-by-side Markdown or JSON comparison.

Built by [Asdale Dynamics, LLC](https://dylanasdale.github.io), the maker of plain-English AI education and practical local-first tools.

> **Informational only. Not financial, tax, legal, or medical advice.** Stipends and tax treatment vary by situation. Confirm every term in writing with your recruiter and a qualified professional.

## The problem

Travel nurse offers are rarely written the same way. One recruiter quotes a taxable hourly rate plus weekly housing and meals. Another quotes a blended weekly gross. A third sends a screenshot with overtime hidden in a footnote. Comparing those numbers by hand makes it easy to miss guaranteed hours, overtime, or a stipend that is not actually paid every week.

This tool puts the offers in one table using the same assumptions, shows what is missing, and gives you language for follow-up questions.

## Features

- Parses recruiter text from files, pasted snippets, or OCR'd screenshots.
- Handles hourly base rates, weekly or monthly housing and meal stipends, overtime rates or multipliers, guaranteed hours, contract length, and recruiter-quoted weekly gross.
- Normalizes taxable weekly pay, weekly stipends, scheduled weekly gross, effective hourly rate, and total contract value.
- Flags missing terms and reconciles quoted weekly gross against the listed terms.
- Exports Markdown and JSON for your own records or a second opinion.
- Optionally drafts plain-English recruiter questions through any OpenAI-compatible endpoint, with Ollama as the default and a built-in fallback.
- No accounts, no cloud database, no API keys in files, and no telemetry.
- Automated pytest suite runs offline.

## Install

Python 3.10 or newer is required.

```bash
python3 -m pip install -e .
```

For the test suite only:

```bash
python3 -m pip install -e '.[test]'
```

## Usage

Compare the three included sample offers and print a Markdown table:

```bash
travelpay compare examples/offer_a.txt examples/offer_b.txt examples/offer_c.txt
```

Save the same comparison as Markdown and JSON:

```bash
travelpay compare examples/offer_a.txt examples/offer_b.txt examples/offer_c.txt --markdown comparison.md --json comparison.json
```

Paste a recruiter message directly. Repeat `--text` for more offers:

```bash
travelpay compare --text "Facility: Pine Grove
Base: $40/hr
Housing: $1,200/week
Meals: $300/week
OT: $60/hr
36 hours guaranteed
13 weeks"
```

Compare a folder of offers. Supported text and image files are picked up automatically:

```bash
travelpay compare examples
```

Draft recruiter questions with the default local Ollama endpoint and write them to a file:

```bash
travelpay compare examples/offer_a.txt examples/offer_b.txt --draft-questions --questions-out questions.txt
```

Point the question drafter at another OpenAI-compatible endpoint or model:

```bash
travelpay compare examples/offer_a.txt --draft-questions --llm-url http://localhost:11434/v1/chat/completions --llm-model llama3.2
```

Use environment variables instead of flags when you prefer:

```bash
export TRAVELPAY_LLM_URL="http://localhost:11434/v1/chat/completions"
export TRAVELPAY_LLM_MODEL="llama3.2"
travelpay compare examples/offer_a.txt --draft-questions
```

`TRAVELPAY_LLM_API_KEY` is optional and read only from the environment. Never put a key in an offer file, the repository, or a shell command you plan to share.

If the endpoint is down or the response cannot be read, the tool falls back to built-in questions and tells you on stderr. That fallback is deterministic and works fully offline.

### Screenshots

Screenshot OCR is optional because it needs the tesseract binary plus two Python packages:

```bash
python3 -m pip install -e '.[ocr]'
```

Install tesseract for your system:

```bash
sudo apt install tesseract-ocr
```

```bash
brew install tesseract
```

Then pass image files:

```bash
travelpay compare screenshot-a.png screenshot-b.jpg
```

OCR is only as good as the screenshot. If the result is messy, paste the recruiter text instead. The parser does not send images anywhere.

### Command reference

```text
travelpay compare [SOURCES ...] [options]

Sources:
  SOURCES                 Text files, image files, or directories
  --text TEXT             Inline recruiter text; repeat for multiple offers

Output:
  --markdown PATH         Write Markdown comparison
  --json PATH             Write JSON comparison
  --questions-out PATH    Write drafted questions (implies --draft-questions)

Questions:
  --draft-questions       Draft questions through an OpenAI-compatible endpoint
  --llm-url URL           Endpoint URL (default: Ollama chat completions)
  --llm-model MODEL       Model name (default: llama3.2)
  --llm-timeout SECONDS   Endpoint timeout (default: 20)
```

Run `travelpay --version` for the installed version and `travelpay compare --help` for the full option list.

## Input terms

The parser is intentionally forgiving. These labels and examples are recognized:

| Term | Example text |
| --- | --- |
| Base rate | `Base rate: $42/hr` or `$40/hr base` |
| Housing stipend | `Housing stipend: $1,300/week` or `Housing: $2,000/month` |
| Meal stipend | `Meal stipend: $350/week` or `Meals: $400/month` |
| Overtime | `Overtime rate: $63/hr` or `OT: 1.5x` |
| Guaranteed hours | `Guaranteed hours: 36/week`, `36 hours guaranteed`, or `3x12` |
| Contract length | `Contract length: 13 weeks`, `13-week contract`, or `13 weeks` |
| Quoted weekly gross | `Weekly gross quoted at $3,000` |
| Offer name | `Facility: Riverbend Medical Center` |

Amounts may include dollar signs, commas, and decimals. A stipend without a unit is assumed to be weekly and the output says so.

## How weekly pay is normalized

The comparison uses a consistent scheduled-pay model:

- **Weekly taxable pay** = base hourly rate × guaranteed hours per week.
- **Weekly stipends** = housing stipend + meal stipend, converted to weekly if the source says monthly or daily.
- **Weekly gross** = weekly taxable pay + weekly stipends.
- **Effective hourly rate** = weekly gross ÷ guaranteed hours per week.
- **Contract total** = weekly gross × contract weeks.

Weekly gross excludes overtime, bonuses, shift differentials, reimbursements, and taxes. Overtime is normalized separately as an hourly rate so you can compare it, but it is not added to the weekly total because the tool does not assume overtime hours. Monthly stipends are converted with `amount × 12 ÷ 52`; daily stipends use `amount × 7`.

If an offer does not include both stipends, the tool does not silently treat the missing one as zero. It leaves weekly gross blank and flags the missing term.

## What gets flagged

- Missing base rate, housing stipend, meal stipend, guaranteed hours, overtime, or contract length.
- A recruiter-quoted weekly gross that is more than $25 away from the calculated scheduled gross.
- An overtime rate that does not match the base rate times the stated multiplier.
- Guaranteed hours that differ across offers, which makes weekly gross comparisons uneven.
- Stipends with no unit, or monthly/daily stipends converted to weekly.
- Shift-style guaranteed hours such as `3x12`.

## Tests

The suite uses pytest and makes no network calls:

```bash
python3 -m pip install -e '.[test]'
python3 -m pytest
```

Expected result with the current suite:

```text
43 passed
```

## Privacy and safety

- Offer files stay on your machine.
- The only network call is the optional question-drafting request to the endpoint you configure.
- No API keys are stored in the repository or written to output files.
- No analytics, telemetry, accounts, or remote database.
- Output files contain only the terms you supplied. Raw source text is not exported.
- The tool does not provide medical, legal, tax, or financial advice.

## Project layout

```text
src/travelpay/
  calculator.py   normalization, flags, ranking
  cli.py          command-line interface
  models.py       contract and comparison data models
  parser.py       recruiter-text parsing
  questions.py    OpenAI-compatible question drafting and fallback
  render.py       Markdown and JSON output
  sources.py      file, directory, and OCR input
tests/            offline pytest suite
examples/         three sample offers
```

## Limitations

- Recruiter formats vary. Unusual wording may need a small edit before parsing.
- OCR quality depends on the screenshot and the local tesseract installation.
- The tool compares scheduled pay only; it does not model taxes, benefits, travel reimbursements, health insurance, or housing costs.
- Bonus, cancellation, and floating policies are surfaced as questions but not scored.
- The tool is a comparison aid, not a recommendation engine.

## License

MIT License. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.
