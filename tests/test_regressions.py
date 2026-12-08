import unittest

from grounded_or_not.claims import Passage, claims, passages
from grounded_or_not.evidence import PolicyIndex
from grounded_or_not.classifier import assess


class ReviewRegressions(unittest.TestCase):
    def verify(self, claim, policy, verdict, reason, *lines):
        result = assess(claim, PolicyIndex(policy).candidates(claim))
        source = policy.splitlines()
        self.assertEqual((result.verdict, result.reason, result.evidence),
                         (verdict, reason, tuple(Passage(source[n-1], n, n) for n in lines)))

    def test_questions_and_embedded_statements(self):
        for policy in ["Contractors are insured?", "Are contractors insured.",
                       "Employees must check managers are trained and contractors are insured.",
                       "Employees must certify that managers are trained and contractors are insured."]:
            with self.subTest(policy=policy):
                self.verify("Contractors are insured.", policy, "UNSUPPORTED", "MISSING_EVIDENCE")

    def test_prohibitions(self):
        ban = "Employees must not export logs."
        self.verify("Employees may export logs.", ban, "UNSUPPORTED", "CONTRADICTION", 1)
        self.verify("Employees may export logs.", "Employees may export logs.\n"+ban,
                    "PARTIAL", "CONFLICTING_POLICY", 1, 2)
        claim = "Temporary employees may export logs."
        self.verify(claim, ban, "UNSUPPORTED", "CONTRADICTION", 1)
        self.verify(claim, ban+"\n"+claim, "SUPPORTED", "MATCH", 2)

    def test_conditional_subgroup_exception_to_general_grant(self):
        grant = "Employees may export logs."
        ban = "Temporary employees must not export logs if denied."
        self.verify(grant, grant+"\n"+ban, "PARTIAL", "EXCEPTION", 1, 2)

    def test_disjoint_conditions(self):
        self.verify("Employees may export logs if approved.",
                    "Temporary employees must not export logs if denied.",
                    "UNSUPPORTED", "MISSING_EVIDENCE")

    def test_quantities(self):
        for claim, policy in [
            ("Employees receive roughly 10 days.", "Employees receive roughly 11 days."),
            ("Alice is on team 7.", "Alice is on team 8."),
            ("Employees receive 10 hours.", "Employees receive 10 days."),
            ("Employees receive $10.", "Employees receive 10 euros."),
        ]:
            with self.subTest(claim=claim):
                self.verify(claim, policy, "UNSUPPORTED", "MISSING_EVIDENCE")
        self.verify("Employees receive $10 per trip.", "Employees receive $11 per trip.",
                    "UNSUPPORTED", "CONTRADICTION", 1)

    def test_wrapped_adjacent_condition(self):
        policy = "Employees may export logs.\rOnly after approval."
        result = assess("Employees may export logs.", PolicyIndex(policy).candidates("Employees may export logs."))
        self.assertEqual((result.verdict, result.reason, result.evidence),
                         ("PARTIAL", "QUALIFICATION", (Passage(policy, 1, 2),)))
        self.assertEqual(list(passages("One.\rTwo."))[1], Passage("Two.", 2, 2))

    def test_empty_and_malformed_claims(self):
        for answer in ["", "   ", "- ", "...", "???"]:
            self.assertEqual(list(claims(answer)), [])

    def test_preserve_quantifier_and_modality(self):
        self.verify("All employees may export logs.", "Employees may export logs.",
                    "UNSUPPORTED", "MISSING_EVIDENCE")
        self.verify("Employees can access the portal.", "Employees may access the portal.",
                    "UNSUPPORTED", "MISSING_EVIDENCE")

class ImperativePolicyTests(unittest.TestCase):
    def test_conflicting_sentences_preserve_both_excerpts(self):
        grant = "Employees may export payroll data."
        prohibition = "Do not export payroll data."
        index = PolicyIndex(f"{grant} {prohibition}")
        candidates = index.candidates(grant)
        result = assess(grant, candidates)
        self.assertEqual((result.verdict, result.confidence, result.reason),
                         ("PARTIAL", "LOW", "CONFLICTING_POLICY"))
        excerpts = (Passage(grant, 1, 1), Passage(prohibition, 1, 1))
        self.assertEqual(set(candidates), set(excerpts))
        self.assertEqual(result.evidence, excerpts)

    def test_different_action_and_conditional_scope(self):
        claim = "Contractors may photograph exhibits."
        for rule, reason in [
            ("Do not photograph exhibits.", "CONTRADICTION"),
            ("Do not photograph exhibits unless authorized.", "EXCEPTION"),
            ("Do not photograph visitors.", "MISSING_EVIDENCE"),
        ]:
            with self.subTest(rule=rule):
                index = PolicyIndex(rule)
                self.assertEqual(assess(claim, index.candidates(claim)).reason, reason)
        index = PolicyIndex("Do not photograph exhibits.")
        machine = "Cameras may photograph exhibits."
        self.assertEqual(assess(machine, index.candidates(machine)).reason, "MISSING_EVIDENCE")

    def test_questions_facts_and_directives(self):
        text = ("Do employees share records? Do not share records? "
                "Do not share records. Do-not-call records are confidential.")
        self.assertEqual(list(claims(text)), [
            "Do not share records.", "Do-not-call records are confidential."
        ])
