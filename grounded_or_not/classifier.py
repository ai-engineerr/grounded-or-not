"""Compare controlled policy statements and record the rule that fired."""

from dataclasses import dataclass
from decimal import Decimal
import re

from .claims import Passage
from .language import normalize

_PREDICATE = r"(?:does|do) not receive|may not|must not|may|must|can|receive|is|are"
_FRAME = re.compile(rf"^(.+?) ({_PREDICATE}) (.+)$")
_QUALIFIER = re.compile(r",?\s+(?=(?:only )?(?:if|unless|except|when|after|before)\b|provided that\b|subject to\b)")
_PREFIX = re.compile(r"^((?:if|unless|when|after|before) .+?),\s*(.+)$")
_QUANTITY = re.compile(r"(?<![\w.,+\-/])\d+(?:\.\d+)?(?![\w,/]|\.\d)")
_COMPOUND = re.compile(rf",? (?:and|but) (?=(?:[^,]+? )?(?:{_PREDICATE}) )")
# Split only complete modal clauses from the supported policy vocabulary.
_INDEPENDENT = re.compile(
    r"(?:[a-z-]+ )?(?:employees|administrators|contractors|managers|auditors) "
    r"(?:may|must)(?: not)? "
    r"(?:read|write|export|download|record|rotate|notify|share|claim|delete) "
    r"(?:the )?(?:[a-z-]+ ){0,2}"
    r"(?:logs|reports|keys|rotation|exports|customers|files|mileage|fines)"
)
_AMBIGUOUS = re.compile(r"\b(?:or|except|unless|not only)\b")
_SCOPE_MODIFIERS = {"full-time", "part-time", "permanent", "temporary", "seasonal"}
_READERS = {"you", "employees", "administrators", "contractors", "managers", "auditors"}


@dataclass(frozen=True)
class Assessment:
    verdict: str
    confidence: str
    reason: str
    explanation: str
    evidence: tuple[Passage, ...] = ()


@dataclass(frozen=True)
class Frame:
    subject: str
    verb: str
    body: str
    conditions: tuple[str, ...]
    negative: bool


def frame(text: str) -> Frame | None:
    prefix = _PREFIX.fullmatch(text)
    condition = ""
    if prefix:
        condition, text = prefix.groups()
    core, *qualifiers = _QUALIFIER.split(text)
    core = core.rstrip(".")
    if core.startswith("do not "):
        subject, verb, body = "", "must not", core.removeprefix("do not ")
    else:
        match = _FRAME.fullmatch(core)
        if not match:
            return None
        subject, verb, body = match.groups()
    if condition:
        qualifiers.append(condition)
    negative = " not" in verb or body.startswith("not ")
    verb = "receive" if verb.endswith("not receive") else verb.removesuffix(" not")
    return Frame(subject, verb, body.removeprefix("not "),
                 tuple(qualifiers), negative)


def scope_relation(claim: str, policy: str) -> str:
    if claim == policy:
        return "same"
    # An unaddressed directive governs readers in the supported policy roles.
    if not policy:
        modifiers, _, role = claim.rpartition(" ")
        if role in _READERS and set(modifiers.split()) <= _SCOPE_MODIFIERS:
            return "same"
    # Restrict containment to word-delimited modifiers on the same subject.
    if policy.endswith(" " + claim) and set(policy[:-len(claim)].split()) <= _SCOPE_MODIFIERS:
        return "policy_narrower"
    if claim.endswith(" " + policy) and set(claim[:-len(policy)].split()) <= _SCOPE_MODIFIERS:
        return "claim_narrower"
    return "different"


def numeric_conflict(claim: str, policy: str) -> bool:
    # Restrict inference to explicit entitlement amounts in a shared template.
    amount = r"(?:[$\u00a3\u20ac]?[0-9]+(?:\.[0-9]+)?)"
    unit = r"(?:days?|hours?|dollars?|euros?|pounds?)"
    entitlement = rf"(?:{amount} {unit}(?: of (?:annual |paid )?leave)?|[$\u00a3\u20ac][0-9]+(?:\.[0-9]+)?)(?: per (?:mile|trip|day|hour|year))?"
    if not all(re.fullmatch(entitlement, body) for body in (claim, policy)):
        return False
    claim_values = _QUANTITY.findall(claim)
    policy_values = _QUANTITY.findall(policy)
    return (
        len(claim_values) == len(policy_values) == 1
        and claim_values != policy_values
        and Decimal(claim_values[0]) != Decimal(policy_values[0])
        and _QUANTITY.sub("#", claim) == _QUANTITY.sub("#", policy)
    )


def component_claims(text: str) -> list[str]:
    # A trailing condition may govern the entire conjunction.
    if _QUALIFIER.search(text) or _PREFIX.match(text) or _AMBIGUOUS.search(text) or re.search(r"\b(?:that|whether|certify|ensure|verify|confirm|believe|report that)\b|[\"\u201c\u201d]", text):
        return [text]
    segments = _COMPOUND.split(text)
    if len(segments) > 1 and all(_INDEPENDENT.fullmatch(part) for part in segments):
        return segments
    return [text]


def _single(claim: str, candidates: list[tuple[str, Passage]]) -> Assessment:
    claim_frame = frame(claim)
    matches, qualifications, conflicts, narrower_conflicts = [], [], [], []
    inherited_bans = []
    for policy, passage in candidates:
        if claim == policy:
            matches.append(passage)
            continue
        policy_frame = frame(policy)
        if not (claim_frame and policy_frame):
            continue
        ban = policy_frame.verb in {"must", "may"} and policy_frame.negative
        cross_modal = ({claim_frame.verb, policy_frame.verb} == {"may", "must"}
                       and (ban or claim_frame.negative))
        if claim_frame.verb == "can" and ban:
            cross_modal = True
        if claim_frame.verb != policy_frame.verb and not cross_modal:
            continue
        relation = scope_relation(claim_frame.subject, policy_frame.subject)
        if relation == "different":
            continue
        same_body = claim_frame.body == policy_frame.body
        different_quantity = claim_frame.verb in {"receive", "is", "are"} and numeric_conflict(
            claim_frame.body, policy_frame.body
        )
        same_conditions = claim_frame.conditions == policy_frame.conditions
        opposite = claim_frame.negative != policy_frame.negative
        if (same_body and opposite) or (different_quantity and not (claim_frame.negative or policy_frame.negative)):
            inherited = (ban and relation in {"same", "claim_narrower"}
                         and set(policy_frame.conditions) <= set(claim_frame.conditions)
                         and (relation == "claim_narrower" or not same_conditions))
            if (relation == "same" and same_conditions) or inherited:
                issue = "Opposite polarity" if opposite else "Different exact quantities in the same wording and unit"
                if inherited:
                    inherited_bans.append(passage)
                else:
                    conflicts.append((issue, passage))
            elif (relation == "policy_narrower" and set(claim_frame.conditions) <= set(policy_frame.conditions)) or (
                relation == "same" and set(claim_frame.conditions) < set(policy_frame.conditions)
            ):
                narrower_conflicts.append(passage)
            continue
        if same_body and not opposite and claim_frame.verb == policy_frame.verb:
            if same_conditions and relation == "same":
                matches.append(passage)
            else:
                qualifications.append(("The action matches, but the eligibility or conditions differ.", passage))

    if conflicts:
        issue, passage = conflicts[0]
        if matches:
            return Assessment("PARTIAL", "LOW", "CONFLICTING_POLICY",
                              f"Policy passages disagree. {issue}.", (matches[0], passage))
        return Assessment("UNSUPPORTED", "HIGH", "CONTRADICTION", issue + ".", (passage,))
    if inherited_bans and not matches:
        return Assessment("UNSUPPORTED", "HIGH", "CONTRADICTION",
                          "The general prohibition covers this subgroup.", (inherited_bans[0],))
    if narrower_conflicts:
        evidence = tuple(matches[:1] + narrower_conflicts[:1])
        return Assessment("PARTIAL", "MEDIUM", "EXCEPTION",
                          "A narrower policy rule conflicts with part of the claim's scope.", evidence)
    if matches:
        return Assessment("SUPPORTED", "HIGH", "MATCH", "The statement matches the policy after normalization.", (matches[0],))
    if qualifications:
        issue, passage = qualifications[0]
        return Assessment("PARTIAL", "MEDIUM", "QUALIFICATION", issue, (passage,))
    return Assessment("UNSUPPORTED", "LOW", "MISSING_EVIDENCE", "No passage establishes the claim under the matching rules.")


def assess(claim: str, candidates: list[Passage]) -> Assessment:
    normalized = normalize(claim)
    parts = component_claims(normalized)
    # A policy sentence may itself contain multiple independent statements.
    clauses = [
        (part, passage)
        for passage in candidates
        for part in component_claims(normalize(passage.text))
    ]
    if len(parts) == 1:
        return _single(normalized, clauses)
    results = [
        _single(part, clauses)
        for part in parts
    ]
    evidence = tuple(dict.fromkeys(p for result in results for p in result.evidence))
    explanation = " ".join(f"[{part}] {result.reason}: {result.explanation}" for part, result in zip(parts, results))
    reasons = {result.reason for result in results}
    if "CONTRADICTION" in reasons:
        return Assessment("UNSUPPORTED", "HIGH", "CONTRADICTION", explanation, evidence)
    verdicts = {result.verdict for result in results}
    if verdicts == {"SUPPORTED"}:
        return Assessment("SUPPORTED", "HIGH", "MATCH", explanation, evidence)
    if verdicts == {"UNSUPPORTED"}:
        return Assessment("UNSUPPORTED", "LOW", "MISSING_EVIDENCE", explanation, evidence)
    confidence = "LOW" if "LOW" in {result.confidence for result in results} else "MEDIUM"
    return Assessment("PARTIAL", confidence, "MIXED_COMPONENTS", explanation, evidence)

