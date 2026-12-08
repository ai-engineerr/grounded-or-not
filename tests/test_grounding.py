import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from grounded_or_not.claims import claims, passages
from grounded_or_not.classifier import assess
from grounded_or_not.evidence import PolicyIndex


ROOT = Path(__file__).resolve().parents[1]


def check(claim, policy):
    return assess(claim, PolicyIndex(policy).candidates(claim))


class TextTests(unittest.TestCase):
    def test_wrapped_evidence_is_exact(self):
        text = "Heading\r\n\r\n- Admins may export files unless\r\n  a hold applies. Staff may read files."
        first, wrapped, last = list(passages(text))
        self.assertEqual((first.start, first.end), (1, 1))
        self.assertEqual(wrapped.text, "- Admins may export files unless\r\n  a hold applies.")
        self.assertEqual((wrapped.start, wrapped.end, last.start), (3, 4, 4))

    def test_decimal_and_bullets(self):
        answer = "- Staff receive 0.50 dollars per mile. Staff may export files.\n- Who qualifies?"
        self.assertEqual(list(claims(answer)), [
            "Staff receive 0.50 dollars per mile.", "Staff may export files."
        ])

    def test_retrieval_orders_ties_and_drops_unrelated_passages(self):
        index = PolicyIndex("Logs are encrypted.\n\nLogs are archived.\n\nVacation starts tomorrow.")
        self.assertEqual([p.start for p in index.candidates("Logs are retained.")], [1, 3])


class ClassifierTests(unittest.TestCase):
    def test_paraphrase(self):
        result = check("Full time staff get 20 days of vacation leave.",
                       "Full-time employees receive 20 days of annual leave.")
        self.assertEqual((result.verdict, result.confidence, result.reason),
                         ("SUPPORTED", "HIGH", "MATCH"))

    def test_numeric_and_polarity_conflicts(self):
        for claim, policy in [
            ("Staff receive 0.84 dollars per mile.", "Employees receive 0.48 dollars per mile."),
            ("Staff can export reports.", "Employees may not export reports."),
            ("Staff receive meal vouchers.", "Employees do not receive meal vouchers."),
        ]:
            with self.subTest(claim=claim):
                result = check(claim, policy)
                self.assertEqual((result.verdict, result.confidence, result.reason),
                                 ("UNSUPPORTED", "HIGH", "CONTRADICTION"))

    def test_similar_passages_do_not_establish_claims(self):
        for claim, policy in [
            ("Staff may share audit logs.", "Employees may delete audit logs."),
            ("Staff receive 40 hours of annual leave.", "Employees receive 5 days of annual leave."),
            ("Staff receive up to 10 days of leave.", "Employees receive up to 20 days of leave."),
            ("Staff receive 10 days of leave.", "Seasonal employees receive 20 days of leave."),
        ]:
            with self.subTest(claim=claim):
                result = check(claim, policy)
                self.assertIn(result.reason, {"MISSING_EVIDENCE", "EXCEPTION"})
                self.assertNotEqual(result.verdict, "SUPPORTED")

    def test_missing_evidence(self):
        result = check("Staff may share logs.", "Employees may delete logs.")
        self.assertEqual((result.verdict, result.confidence, result.reason, result.evidence),
                         ("UNSUPPORTED", "LOW", "MISSING_EVIDENCE", ()))

    def test_eligibility_and_conditions(self):
        for policy in [
            "Full-time employees may download reports.",
            "Employees may download reports only if they have approval.",
            "Employees may download reports unless a hold applies.",
            "If they have approval, employees may download reports.",
        ]:
            with self.subTest(policy=policy):
                result = check("Employees may download reports.", policy)
                self.assertEqual((result.verdict, result.reason), ("PARTIAL", "QUALIFICATION"))

    def test_narrower_exception_overrides_literal_match(self):
        result = check("Employees may export logs.",
                       "Employees may export logs. Employees may export logs if approved.\n"
                       "Temporary employees may not export logs.")
        self.assertEqual((result.verdict, result.reason), ("PARTIAL", "EXCEPTION"))
        self.assertEqual([p.start for p in result.evidence], [1, 2])

    def test_disagreeing_policy_passages(self):
        result = check("Employees may export logs.",
                       "Employees may export logs. Employees may not export logs.")
        self.assertEqual((result.verdict, result.reason), ("PARTIAL", "CONFLICTING_POLICY"))
        self.assertEqual(len(result.evidence), 2)

    def test_compound_claims(self):
        policy = "Employees may export logs and employees must record exports. Employees may not share logs."
        for ending, expected in [
            ("employees must record exports.", "MATCH"),
            ("employees must notify customers.", "MIXED_COMPONENTS"),
            ("employees may share logs.", "CONTRADICTION"),
        ]:
            with self.subTest(ending=ending):
                result = check("Employees may export logs and " + ending, policy)
                self.assertEqual(result.reason, expected)

    def test_shared_qualifier_stays_attached(self):
        result = check("Employees may read logs and employees may export logs only if approved.",
                       "Employees may read logs. Employees may export logs.")
        self.assertNotEqual(result.verdict, "SUPPORTED")


class CLITests(unittest.TestCase):
    def run_cli(self, policy, answer):
        return subprocess.run(
            [sys.executable, "-m", "grounded_or_not", "--policy", str(policy), "--answer", str(answer)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )

    def test_examples(self):
        expected = {
            "leave": [
                "SUPPORTED | confidence HIGH | MATCH",
                "PARTIAL | confidence MEDIUM | QUALIFICATION",
                "UNSUPPORTED | confidence HIGH | CONTRADICTION",
            ],
            "expenses": [
                "SUPPORTED | confidence HIGH | MATCH",
                "UNSUPPORTED | confidence HIGH | CONTRADICTION",
                "UNSUPPORTED | confidence HIGH | CONTRADICTION",
                "UNSUPPORTED | confidence LOW | MISSING_EVIDENCE",
            ],
            "access": [
                "PARTIAL | confidence MEDIUM | EXCEPTION",
                "PARTIAL | confidence MEDIUM | QUALIFICATION",
                "PARTIAL | confidence LOW | MIXED_COMPONENTS",
            ],
        }
        for case, statuses in expected.items():
            with self.subTest(case=case):
                directory = ROOT / "examples" / case
                result = self.run_cli(directory / "policy.txt", directory / "answer.txt")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual([line.strip() for line in result.stdout.splitlines()
                                  if " | confidence " in line], statuses)
                if case == "access":
                    self.assertIn("Evidence [5-6]: Administrators may download reports unless\n"
                                  "the workspace is under a legal hold.", result.stdout)

    def test_input_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.txt"
            policy = ROOT / "examples" / "leave" / "policy.txt"
            result = self.run_cli(path, path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Could not read policy file", result.stderr)
            for data, message in [
                (b" \n", "Answer file is empty"),
                (b"\xff", "Answer file must be UTF-8"),
                (b"Who qualifies?", "Answer contains no checkable statements"),
            ]:
                with self.subTest(message=message):
                    path.write_bytes(data)
                    result = self.run_cli(policy, path)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(message, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
