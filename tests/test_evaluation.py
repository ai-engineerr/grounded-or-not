import copy
import json
import subprocess
import sys
import unittest

from grounded_or_not.evaluate import DEFAULT, evaluate, metrics


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads(DEFAULT.read_text(encoding="utf-8"))
        self.report = evaluate(self.cases)

    def test_reproducible_without_mutating_annotations(self):
        original = copy.deepcopy(self.cases)
        self.assertEqual(evaluate(self.cases), self.report)
        self.assertEqual(original, self.cases)

    def test_confusion_orientation_and_denominators(self):
        matrix = {"SUPPORTED": {"SUPPORTED": 1, "PARTIAL": 0, "UNSUPPORTED": 1},
                  "PARTIAL": {"SUPPORTED": 0, "PARTIAL": 0, "UNSUPPORTED": 0},
                  "UNSUPPORTED": {"SUPPORTED": 0, "PARTIAL": 0, "UNSUPPORTED": 1}}
        report = metrics(matrix)
        self.assertEqual(report["accuracy"], 2/3)
        self.assertEqual(report["per_label"]["SUPPORTED"]["recall"], 0.5)
        self.assertEqual(report["per_label"]["UNSUPPORTED"]["precision"], 0.5)
        self.assertAlmostEqual(report["macro_f1"], 4/9)

    def test_boundary_failure_is_separate_from_classifier(self):
        case = next(c for c in self.cases if c["id"] == "bullet-boundaries")
        result = evaluate([case])
        self.assertEqual(result["classification"]["correct"], 2)
        self.assertEqual(result["pipeline"]["correct"], 0)
        self.assertEqual(result["extraction"]["extracted"], 1)
        self.assertEqual(len(result["extraction_errors"]), 3)

    def test_false_support_preserves_gold_and_evidence(self):
        failure = next(e for e in self.report["classification_errors"] if e["case"] == "case-sensitive-code")
        self.assertEqual((failure["false_positive_for"], failure["false_negative_for"]),
                         ("SUPPORTED", "UNSUPPORTED"))
        self.assertEqual(failure["gold_lines"], [1])
        self.assertIn("AbC7", failure["cited"][0]["text"])

    def test_invalid_benchmark(self):
        for value in [None, [], {}, [None], [dict(id="bad", policy="", answer="a")]]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluate(value)
        self.cases[0]["claims"][0]["lines"] = [999]
        with self.assertRaisesRegex(ValueError, "evidence lines"):
            evaluate(self.cases)

    def test_missing_dataset_cli(self):
        result = subprocess.run([sys.executable, "-m", "grounded_or_not.evaluate",
                                 "--dataset", str(DEFAULT.with_suffix(".missing"))],
                                cwd=DEFAULT.parents[1], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)
