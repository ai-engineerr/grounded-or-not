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
        self.assertIn("Policy lines 5–6", [item.label for item in app.button])
        self.assertTrue(any("under a legal hold" in item.value for item in app.code))

    def test_filter_highlight_and_stale_snapshot(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(str(ROOT / "streamlit_app.py")).run()
        app.button[0].click().run()
        app.button[1].click().run()
        app.radio[0].set_value("PARTIAL").run()
        cards = [item.value for item in app.markdown if "**Claim" in item.value]
        self.assertEqual(cards, ["**Claim 2 · PARTIAL**"])
        app.button(key="citation_2_0").click().run()
        self.assertIn("<mark>  3", app.get("html")[0].proto.body)
        app.text_area[0].set_value("A new policy.").run()
        self.assertIn("last check", app.warning[0].value)
        self.assertIn("annual leave", app.get("html")[0].proto.body)
        app.button[1].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.warning)
        self.assertFalse(app.get("html"))
        self.assertEqual(app.radio[0].value, "All")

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
