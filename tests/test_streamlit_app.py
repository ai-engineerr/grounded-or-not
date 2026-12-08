import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Install demo requirements for UI tests")
class DemoTests(unittest.TestCase):
    def test_example_to_evidence(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
        app.selectbox[0].select("Account access").run()
        app.button[0].click().run()
        self.assertIn("Administrators", app.text_area[0].value)
        app.button[1].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any("PARTIAL" in item.value for item in app.markdown))
        self.assertIn("Policy lines 5–6", [item.value for item in app.caption])
        self.assertTrue(any("under a legal hold" in item.value for item in app.code))

    def test_validation(self):
        from streamlit_app import check

        for policy, answer, message in [
            (" ", "A.", "reference policy"),
            ("A.", "", "answer"),
            ("a" * 12001, "A.", "12,000"),
            ("A.", "a" * 3001, "3,000"),
            ("A.", "Why?", "no checkable"),
            ("Why?", "A.", "no factual"),
            ("A.", "A. " * 31, "30 claims"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                check(policy, answer)
