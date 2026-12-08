"""Rank policy passages. Ranking scores stay inside this module."""

from .claims import Passage, assertion, passages
from .language import normalize, terms


class PolicyIndex:
    def __init__(self, text: str):
        self.entries = [(p, terms(normalize(p.text))) for p in passages(text) if assertion(p.text)]

    def candidates(self, claim: str) -> list[Passage]:
        query = terms(normalize(claim))
        ranked = sorted(self.entries, key=lambda row: -len(row[1] & query))
        # Keep all overlapping passages so a lower-ranked exception can still be checked.
        return [passage for passage, tokens in ranked if tokens & query]
