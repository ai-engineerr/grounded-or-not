import json
import unittest

from grounded_or_not.development_review import development_diagnostics, diagnostics, rate
from grounded_or_not.evaluate import DEFAULT, evaluate


class DevelopmentReviewTests(unittest.TestCase):
    def test_historical_and_reviewed_populations(self):
        cases = json.loads(DEFAULT.read_text(encoding="utf-8"))
        self.assertEqual(evaluate(cases)["classification"]["correct"], 19)
        report = development_diagnostics(cases)
        scored = report["reviewed_development"]
        self.assertEqual(scored["verdict_accuracy"], rate(18, 23))
        self.assertEqual(scored["reason_accuracy"], rate(17, 23))
        self.assertEqual(scored["disputed"][0]["claim"], "They may authorize overtime.")
        self.assertEqual(scored["citation_claims"], 21)
        self.assertEqual(scored["citation_precision"], rate(15, 15))
        self.assertEqual(scored["citation_recall"], rate(15, 20))
        self.assertEqual(report["independent_holdout"]["cases"], 0)
        pairs = report["paraphrase_robustness"]["results"]
        self.assertEqual(sum(p["verdict_changed"] for p in pairs), 2)
        self.assertEqual(sum(p["reason_changed"] for p in pairs), 3)

    def test_verdict_can_pass_with_wrong_reason_and_missing_citation(self):
        text = "Employees receive 3 weeks of annual leave."
        cases = [dict(id="unit", policy="Employees receive 3 days of annual leave.",
                      claims=[dict(text=text, verdict="UNSUPPORTED", lines=[1])])]
        review = {"unit": {text: {"reason": "CONTRADICTION"}}}
        scored = diagnostics(cases, review, [])["reviewed_development"]
        self.assertEqual(scored["errors"]["verdict"], [])
        self.assertEqual(scored["errors"]["reason"][0]["predicted"], "MISSING_EVIDENCE")
        self.assertEqual(scored["errors"]["citation"][0]["cited"], [])
        self.assertIsNone(scored["citation_precision"]["value"])
        self.assertEqual(scored["citation_recall"], rate(0, 1))
