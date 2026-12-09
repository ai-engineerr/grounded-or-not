import importlib.util
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

if importlib.util.find_spec("fastapi"):
    from fastapi.testclient import TestClient
    from grounded_or_not.api import app
else:
    app = None


@unittest.skipUnless(app, "Install requirements-api.txt for API tests")
class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, raise_server_exceptions=False)

    def post(self, reference, answer):
        return self.client.post("/validate", json={"reference": reference, "answer": answer})

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok", "api_version": "1.0"})

    def test_supported_partial_unsupported_and_multiple(self):
        response = self.post(
            "Full-time employees receive 20 days of annual leave after probation.\n"
            "Employees may not claim parking fines.",
            "- Full-time employees receive 20 days of annual leave after probation.\n"
            "- Full-time employees receive 20 days of annual leave.\n"
            "- Employees may claim parking fines.")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["overall_verdict"], "UNSUPPORTED")
        self.assertEqual(body["summary"], {"SUPPORTED": 1, "PARTIAL": 1, "UNSUPPORTED": 1})
        self.assertEqual([c["reason"] for c in body["claims"]],
                         ["MATCH", "QUALIFICATION", "CONTRADICTION"])
        self.assertEqual(body["claims"][1]["evidence"][0]["start_line"], 1)

    def test_conflicting_policy(self):
        response = self.post("Employees may export payroll data. Do not export payroll data.",
                             "Employees may export payroll data.")
        self.assertEqual(response.status_code, 200)
        result = response.json()["claims"][0]
        self.assertEqual((result["verdict"], result["confidence"], result["reason"]),
                         ("PARTIAL", "LOW", "CONFLICTING_POLICY"))
        self.assertEqual([e["text"] for e in result["evidence"]],
                         ["Employees may export payroll data.", "Do not export payroll data."])

    def test_invalid_inputs(self):
        for body in [{}, {"reference": 5, "answer": "A."}, {"reference": "A."},
                     {"reference": "A.", "answer": "A.", "extra": "x"},
                     {"reference": " ", "answer": "A."},
                     {"reference": "A.", "answer": "Why?"},
                     {"reference": "A." * 6001, "answer": "A."},
                     {"reference": "A.", "answer": "A." * 1501},
                     {"reference": "A.", "answer": "A. " * 31}]:
            with self.subTest(fields=list(body)):
                response = self.client.post("/validate", json=body)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("Traceback", response.text)
                self.assertNotIn("A." * 100, response.text)
        self.assertEqual(self.client.post("/validate", content="{", headers={"content-type": "application/json"}).status_code, 422)

    def test_exact_field_limits_and_overflow(self):
        for field, limit in (("reference", 12_000), ("answer", 3_000)):
            body = {"reference": "Employees may export logs.", "answer": "Employees may export logs."}
            body[field] = "Employees may export logs." + " " * (limit - 26)
            self.assertEqual(len(body[field]), limit)
            self.assertEqual(self.client.post("/validate", json=body).status_code, 200)
            body[field] += "x"
            self.assertEqual(self.client.post("/validate", json=body).status_code, 422)

    def test_body_size_before_parsing(self):
        raw = b'{"reference":"' + b'x' * 20_001
        response = self.client.post("/validate", content=raw,
                                    headers={"content-type": "application/json"})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["detail"], "Request body exceeds 20000 bytes.")

    def test_overall_verdict_precedence(self):
        policy = "Employees may export logs.\nFull-time employees receive 20 days of annual leave after probation."
        for answer, expected in [
            ("Employees may export logs.", "SUPPORTED"),
            ("Employees receive 20 days of annual leave.", "PARTIAL"),
            ("Employees may export logs. Employees receive 20 days of annual leave.", "PARTIAL"),
            ("Employees receive 20 days of annual leave. Employees may delete logs.", "UNSUPPORTED"),
        ]:
            with self.subTest(answer=answer):
                self.assertEqual(self.post(policy, answer).json()["overall_verdict"], expected)

    def test_exact_multiline_and_crlf_evidence(self):
        for newline in ("\n", "\r\n"):
            policy = f"Heading{newline}{newline}Employees may export logs unless{newline}approved."
            result = self.post(policy, "Employees may export logs.").json()["claims"][0]
            self.assertEqual(result["evidence"], [{
                "text": f"Employees may export logs unless{newline}approved.",
                "start_line": 3, "end_line": 4,
            }])

    def test_concurrent_requests_are_isolated(self):
        policies = ("Employees may export logs.", "Employees may not export logs.")
        def run(number):
            response = self.post(policies[number % 2], "Employees may export logs.")
            return response.json()["claims"][0]["verdict"]
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(run, range(40)))
        self.assertEqual(results, ["SUPPORTED", "UNSUPPORTED"] * 20)

    def test_malformed_top_level_types(self):
        for value in ([], None, "text", 5):
            with self.subTest(value=value):
                response = self.client.post("/validate", json=value)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("Traceback", response.text)

    def test_unexpected_error_is_generic(self):
        with patch("grounded_or_not.api.assess", side_effect=RuntimeError("private-policy-text")):
            response = self.post("Employees may export logs.", "Employees may export logs.")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private-policy-text", response.text)
