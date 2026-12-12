from __future__ import annotations

import argparse
import sys
from pathlib import Path

from travelpay import __version__
from travelpay.calculator import compare_contracts
from travelpay.models import Contract
from travelpay.parser import ParseError, parse_contract
from travelpay.questions import draft_questions
from travelpay.render import render_json, render_markdown
from travelpay.sources import SourceError, expand_sources, read_source


class CliError(Exception):
    """Raised for user-facing command input problems."""

    def __init__(self, message: str = "The command could not be completed.") -> None:
        super().__init__(message)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="travelpay",
        description="Compare travel nurse contract pay packages from recruiter texts or screenshots.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    compare = subparsers.add_parser(
        "compare",
        help="Compare one or more offers and print or export the results.",
    )
    compare.add_argument(
        "sources",
        nargs="*",
        help="Text files, screenshot images, or directories containing offers.",
    )
    compare.add_argument(
        "--text",
        action="append",
        default=[],
        metavar="TEXT",
        help="Inline recruiter text for an offer. Repeat for multiple offers.",
    )
    compare.add_argument("--markdown", metavar="PATH", help="Write the comparison as Markdown.")
    compare.add_argument("--json", metavar="PATH", help="Write the comparison as JSON.")
    compare.add_argument(
        "--draft-questions",
        action="store_true",
        help="Draft recruiter questions with a local OpenAI-compatible endpoint, with a built-in fallback.",
    )
    compare.add_argument(
        "--questions-out",
        metavar="PATH",
        help="Write drafted recruiter questions to a plain-text file (implies --draft-questions).",
    )
    compare.add_argument(
        "--llm-url",
        metavar="URL",
        help=(
            "OpenAI-compatible chat endpoint. Defaults to TRAVELPAY_LLM_URL or "
            "http://localhost:11434/v1/chat/completions (Ollama)."
        ),
    )
    compare.add_argument(
        "--llm-model",
        metavar="MODEL",
        help="Model name. Defaults to TRAVELPAY_LLM_MODEL or llama3.2.",
    )
    compare.add_argument(
        "--llm-timeout",
        type=float,
        default=20.0,
        metavar="SECONDS",
        help="Endpoint timeout in seconds. Default: 20.",
    )
    return parser


def _load_contracts(args: argparse.Namespace) -> list[Contract]:
    contracts: list[Contract] = []
    paths = expand_sources(args.sources)
    for path in paths:
        text = read_source(path)
        try:
            contracts.append(parse_contract(text, fallback_name=path.stem))
        except ParseError as exc:
            raise ParseError(f"{path}: {exc}") from exc

    for position, text in enumerate(args.text, start=1):
        try:
            contracts.append(parse_contract(text, fallback_name=f"Recruiter text {position}"))
        except ParseError as exc:
            raise ParseError(f"inline text {position}: {exc}") from exc

    if not contracts:
        raise CliError("Provide at least one source file, directory, or --text offer.")

    counts: dict[str, int] = {}
    for contract in contracts:
        counts[contract.name] = counts.get(contract.name, 0) + 1
        if counts[contract.name] > 1:
            contract.name = f"{contract.name} ({counts[contract.name]})"
    return contracts


def _write_text(path_value: str, content: str) -> Path:
    path = Path(path_value).expanduser()
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        contracts = _load_contracts(args)
        comparison = compare_contracts(contracts)

        questions_text = None
        questions_result = None
        if args.draft_questions or args.questions_out:
            questions_result = draft_questions(
                comparison,
                endpoint=args.llm_url,
                model=args.llm_model,
                timeout=args.llm_timeout,
            )
            questions_text = questions_result.text

        markdown = render_markdown(
            comparison,
            questions=questions_text,
            question_source=questions_result.source if questions_result else None,
        )
        json_output = render_json(
            comparison,
            questions=questions_text,
            question_source=questions_result.source if questions_result else None,
        )

        wrote_files = False
        if args.markdown:
            path = _write_text(args.markdown, markdown)
            print(f"Wrote Markdown comparison to {path}")
            wrote_files = True
        if args.json:
            path = _write_text(args.json, json_output)
            print(f"Wrote JSON comparison to {path}")
            wrote_files = True
        if args.questions_out and questions_text:
            path = _write_text(args.questions_out, questions_text + "\n")
            print(f"Wrote recruiter questions to {path}")
            wrote_files = True

        if not args.markdown and not args.json:
            print(markdown, end="")

        if questions_result and questions_result.source == "fallback":
            print(
                "note: LLM endpoint unavailable; used built-in recruiter questions "
                f"({questions_result.detail}).",
                file=sys.stderr,
            )

        if questions_text and wrote_files and (args.markdown or args.json):
            print()
            print("Recruiter questions:")
            print(questions_text)

    except (CliError, ParseError, SourceError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return 0
