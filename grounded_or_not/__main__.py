"""Command-line entry point."""

import argparse
from pathlib import Path
import sys

from .claims import claims
from .classifier import assess
from .evidence import PolicyIndex


def read_text(path: Path, label: str) -> str:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            text = file.read()
    except UnicodeError as error:
        raise ValueError(f"{label} file must be UTF-8: {path}") from error
    except OSError as error:
        raise ValueError(f"Could not read {label.lower()} file {path}: {error.strerror}") from error
    if not text.strip():
        raise ValueError(f"{label} file is empty: {path}")
    return text


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check answer claims against a reference policy.")
    parser.add_argument("--policy", required=True, type=Path, help="UTF-8 policy text")
    parser.add_argument("--answer", required=True, type=Path, help="UTF-8 answer text")
    args = parser.parse_args(argv)
    try:
        policy = PolicyIndex(read_text(args.policy, "Policy"))
        statements = list(claims(read_text(args.answer, "Answer")))
        if not statements:
            raise ValueError("Answer contains no checkable statements.")
    except ValueError as error:
        parser.error(str(error))

    for number, claim in enumerate(statements, 1):
        result = assess(claim, policy.candidates(claim))
        if number > 1:
            print()
        print(f"{number}. {claim}")
        print(f"   {result.verdict} | confidence {result.confidence} | {result.reason}")
        print(f"   {result.explanation}")
        for excerpt in result.evidence:
            location = str(excerpt.start) if excerpt.start == excerpt.end else f"{excerpt.start}-{excerpt.end}"
            # Let the output stream translate newlines once, including on Windows.
            display = excerpt.text.replace("\r\n", "\n").replace("\r", "\n")
            sys.stdout.write(f"   Evidence [{location}]: {display}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
