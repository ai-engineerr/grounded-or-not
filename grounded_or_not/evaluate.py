"""Evaluate the baseline on annotated claims and on extracted answer text."""

import argparse
from collections import Counter
import json
from pathlib import Path

from .claims import claims
from .classifier import assess
from .evidence import PolicyIndex
from .development_review import development_diagnostics

LABELS = ("SUPPORTED", "PARTIAL", "UNSUPPORTED")
DEFAULT = Path(__file__).resolve().parents[1] / "benchmark" / "cases.json"


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate(cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty list of cases.")
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or not all(nonempty(case.get(k)) for k in ("id", "policy", "answer")):
            raise ValueError("Each case needs a nonempty id, policy and answer.")
        if case["id"] in ids:
            raise ValueError(f"Duplicate case id: {case['id']}")
        ids.add(case["id"])
        annotations = case.get("claims")
        if not isinstance(annotations, list) or not annotations:
            raise ValueError(f"Missing gold claims in {case['id']}")
        for gold in annotations:
            if not isinstance(gold, dict) or not all(nonempty(gold.get(k)) for k in ("text", "rationale")):
                raise ValueError(f"Invalid annotation in {case['id']}")
            lines = gold.get("lines")
            if (gold.get("verdict") not in LABELS or not isinstance(lines, list)
                    or any(type(n) is not int or not 1 <= n <= len(case["policy"].splitlines()) for n in lines)
                    or (gold["verdict"] != "UNSUPPORTED" and not lines)):
                raise ValueError(f"Invalid verdict or evidence lines in {case['id']}")


def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def metrics(matrix):
    per_label = {}
    for label in LABELS:
        tp = matrix[label][label]
        actual = sum(matrix[label].values())
        predicted = sum(row[label] for row in matrix.values())
        per_label[label] = dict(support=actual, precision=ratio(tp, predicted),
                                recall=ratio(tp, actual), f1=ratio(2 * tp, actual + predicted))
    correct = sum(matrix[label][label] for label in LABELS)
    total = sum(sum(row.values()) for row in matrix.values())
    return dict(correct=correct, total=total, accuracy=ratio(correct, total), per_label=per_label,
                macro_f1=sum(row["f1"] for row in per_label.values()) / len(LABELS),
                confusion_matrix=matrix)


def evaluate(cases):
    validate(cases)
    matrix = {label: dict.fromkeys(LABELS, 0) for label in LABELS}
    errors, extraction_errors = [], []
    matched = extracted = end_to_end = 0
    for case in cases:
        index = PolicyIndex(case["policy"])
        remaining = Counter(claims(case["answer"]))
        extracted += remaining.total()
        for gold in case["claims"]:
            text, expected = gold["text"], gold["verdict"]
            candidates = index.candidates(text)
            result = assess(text, candidates)
            predicted = result.verdict
            matrix[expected][predicted] += 1
            if remaining[text]:
                remaining[text] -= 1
                matched += 1
                end_to_end += predicted == expected
            else:
                extraction_errors.append(dict(case=case["id"], missing=text, expected=expected,
                                              predicted=None, gold_lines=gold["lines"],
                                              reason="No extracted span matched this gold claim.",
                                              potential_improvement="Inspect boundaries around the missing span."))
            if predicted != expected:
                if predicted == "SUPPORTED":
                    suggestion = "Check whether normalization erased a material distinction."
                elif expected == "PARTIAL":
                    suggestion = "Inspect whether the component parser retained independent details."
                else:
                    suggestion = "Check retrieval coverage, then test a scoped paraphrase or quantity rule."
                errors.append(dict(case=case["id"], claim=text, expected=expected, predicted=predicted,
                                   false_positive_for=predicted, false_negative_for=expected,
                                   gold_lines=gold["lines"], gold_reason=gold["rationale"],
                                   baseline_reason=result.reason, explanation=result.explanation,
                                   retrieved=[vars(p) for p in candidates],
                                   cited=[vars(p) for p in result.evidence], potential_improvement=suggestion))
        for extra in remaining.elements():
            candidates = index.candidates(extra)
            result = assess(extra, candidates)
            extraction_errors.append(dict(case=case["id"], extra=extra, expected=None, predicted=result.verdict,
                                          reason="The extracted span has no exact gold counterpart.",
                                          potential_improvement="Compare this span with adjacent annotated claims.",
                                          retrieved=[vars(p) for p in candidates]))
    scores = metrics(matrix)
    return dict(cases=len(cases), classification=scores,
                extraction=dict(matched=matched, extracted=extracted, gold=scores["total"],
                                precision=ratio(matched, extracted), recall=ratio(matched, scores["total"])),
                pipeline=dict(correct=end_to_end, precision=ratio(end_to_end, extracted),
                              recall=ratio(end_to_end, scores["total"])),
                classification_errors=errors, extraction_errors=extraction_errors)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT)
    args = parser.parse_args(argv)
    try:
        cases = json.loads(args.dataset.read_text(encoding="utf-8-sig"))
        report = evaluate(cases)
        if args.dataset.resolve() == DEFAULT.resolve():
            report = dict(historical_development=report, **development_diagnostics(cases))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
