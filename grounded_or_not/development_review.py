"""Additional diagnostics on reviewed development annotations."""

import json
from pathlib import Path

from .classifier import assess
from .evidence import PolicyIndex

ROOT = Path(__file__).resolve().parents[1] / "benchmark"


def rate(numerator, denominator):
    return dict(numerator=numerator, denominator=denominator,
                value=numerator / denominator if denominator else None)


def diagnostics(cases, review, probes):
    errors = {key: [] for key in ("verdict", "reason", "citation")}
    disputed, unscorable, robustness = [], [], []
    accepted = citation_count = overlap = cited_total = required_total = 0
    by_id = {case["id"]: case for case in cases}
    if review.keys() != by_id.keys():
        raise ValueError("Development review case IDs differ from the benchmark.")
    for case in cases:
        index = PolicyIndex(case["policy"])
        notes = review[case["id"]]
        if notes.keys() != {g["text"] for g in case["claims"]}:
            raise ValueError("Development review claims differ from the benchmark.")
        for gold in case["claims"]:
            claim = gold["text"]
            note = notes[claim]
            ref = dict(case=case["id"], claim=claim)
            if "dispute" in note:
                disputed.append(dict(**ref, explanation=note["dispute"]))
                continue
            accepted += 1
            result = assess(claim, index.candidates(claim))
            for key, expected, actual in [
                ("verdict", gold["verdict"], result.verdict),
                ("reason", note["reason"], result.reason),
            ]:
                if expected != actual:
                    errors[key].append(dict(**ref, expected=expected, predicted=actual))
            if "citation_limitation" in note:
                unscorable.append(dict(**ref, explanation=note["citation_limitation"]))
                continue
            required = set(gold["lines"])
            cited = {line for p in result.evidence for line in range(p.start, p.end + 1)}
            citation_count += 1
            overlap += len(required & cited)
            cited_total += len(cited)
            required_total += len(required)
            if required != cited:
                errors["citation"].append(dict(**ref, required=sorted(required), cited=sorted(cited)))

    for probe in probes:
        case = by_id[probe["case"]]
        if probe["original"] not in review[case["id"]]:
            raise ValueError("Unknown probe source claim.")
        index = PolicyIndex(case["policy"])
        before, after = [assess(text, index.candidates(text))
                         for text in (probe["original"], probe["variant"])]
        robustness.append(dict(**probe, original_result=[before.verdict, before.reason],
                               variant_result=[after.verdict, after.reason],
                               verdict_changed=before.verdict != after.verdict,
                               reason_changed=before.reason != after.reason))

    return dict(reviewed_development=dict(
        cases=len(cases), disputed=disputed, verdict_accuracy=rate(accepted-len(errors["verdict"]), accepted),
        reason_accuracy=rate(accepted-len(errors["reason"]), accepted), errors=errors,
        citation_claims=citation_count, citation_limitations=unscorable,
        citation_precision=rate(overlap, cited_total), citation_recall=rate(overlap, required_total)),
        independent_holdout=dict(status="unavailable", cases=0),
        paraphrase_robustness=dict(pairs=len(robustness), results=robustness))


def development_diagnostics(cases):
    def load(filename):
        return json.loads((ROOT / filename).read_text(encoding="utf-8"))
    return diagnostics(cases, load("development-review.json"), load("probes.json"))
