# Grounded or Not

Grounded or Not checks individual claims in a generated answer against a supplied English policy. Each result includes a verdict, a confidence label, a reason code, and the policy excerpts used by the rule. The checker runs locally with Python’s standard library and requires no API key.

[Try the interactive demo](https://grounded-or-not.streamlit.app/) · [Explore the sample policies](examples/) · [Read the evaluation report](benchmark/README.md)

## Try it

From the repository root with Python 3.10 or later:

```sh
python -m grounded_or_not --policy examples/leave/policy.txt --answer examples/leave/answer.txt
```

The leave policy grants full-time employees 20 days **after probation**. An answer that repeats the entitlement but drops that condition produces:

```text
2. Full-time employees receive 20 days of annual leave.
   PARTIAL | confidence MEDIUM | QUALIFICATION
   The action matches, but the eligibility or conditions differ.
   Evidence [3]: Full-time employees receive 20 days of annual leave after probation.
```

Replace the two paths with your own UTF-8 text files. Separate headings and paragraphs with blank lines. Use sentences or bullets for individual assertions and keep exceptions close to the rules they qualify. A successful check exits with code 0 for every verdict. Invalid inputs exit with code 2 and a diagnostic on stderr.

| Example | What to look for |
| --- | --- |
| [Leave](examples/leave/) | A supported paraphrase, an omitted qualifier, and a wrong numerical entitlement |
| [Expenses](examples/expenses/) | A swapped mileage rate, a prohibited expense, and a benefit the policy never mentions |
| [Access](examples/access/) | A subgroup exception, evidence spanning two lines, and a partly supported compound claim |

## Architecture and integration

In a policy assistant that uses retrieval-augmented generation (RAG), run the checker **after the model drafts its answer and before the application displays it**. Pass the authoritative policy text alongside the draft. The upstream retriever decides which source the application trusts. Inside the checker, a separate retrieval step finds evidence for each claim within that source.

```mermaid
flowchart TD
    Policy["Reference policy text"] --> Index["Build policy passage index"]
    Draft["Generated answer"] --> Extract["Extract ordered claims"]
    Extract --> Retrieve["Retrieve passages for each claim"]
    Index --> Retrieve
    Retrieve --> Assess["Compare claim with candidate passages"]
    Assess --> Results["Verdict, confidence, reason and cited lines"]
    Results --> App["Caller displays, routes or records the result"]
```

1. [Claim extraction](grounded_or_not/claims.py) segments sentences and bullets. Policy passages retain their original text and 1-based line ranges.
2. [Evidence retrieval](grounded_or_not/evidence.py) ranks passages by overlap after [normalization](grounded_or_not/language.py). Ties retain document order. Lower-ranked passages remain available so a second rule or exception can affect the result.
3. [Classification](grounded_or_not/classifier.py) compares recognized actors, actions, polarity, quantities and conditions. Retrieval scores stay inside the index. The classifier returns a structured assessment, including both excerpts when applicable passages conflict.
4. The [CLI](grounded_or_not/__main__.py), [Streamlit app](streamlit_app.py), and [evaluation runner](grounded_or_not/evaluate.py) call the same checker functions.

### Use it from an existing application

```python
from grounded_or_not.claims import claims
from grounded_or_not.classifier import assess
from grounded_or_not.evidence import PolicyIndex

policy = "Employees may export payroll data. Do not export payroll data."
draft = "Employees may export payroll data."

index = PolicyIndex(policy)
for claim in claims(draft):
    result = assess(claim, index.candidates(claim))
    print(result.verdict, result.confidence, result.reason)
    for passage in result.evidence:
        print(passage.start, passage.end, passage.text)
```

This example returns `PARTIAL LOW CONFLICTING_POLICY` and cites both sentences. A support application could show those excerpts to a reviewer before releasing the answer. An offline evaluation job could run the same functions over saved drafts to compare model or prompt versions. Routing, storage, source selection and generation belong to the calling application. If it supplies only a retrieved fragment, the checker can miss exceptions elsewhere in the policy. Keep line references tied to the exact policy version supplied.

## Interpret a result

| Verdict | Meaning |
| --- | --- |
| `SUPPORTED` | The rules matched the claim or all recognized components to the policy. |
| `PARTIAL` | A qualifier, exception, mixed component, or conflicting passage limits support. Inspect the reason and evidence. |
| `UNSUPPORTED` | `CONTRADICTION` identifies opposing evidence. `MISSING_EVIDENCE` means the matching rules found insufficient support. |

Confidence describes the rule outcome. An exact contradiction can be **HIGH** confidence even though the claim is **UNSUPPORTED**. These labels are not calibrated probabilities.

## Evaluation

```sh
python -m grounded_or_not.evaluate
```

The command writes a JSON report covering verdicts, extraction, reasons, citations and paraphrase probes. The development benchmark contains nine policy/answer cases with 24 labeled claims.

| Measure | Result |
| --- | ---: |
| Historical verdict accuracy | 19/24 (79.17%) |
| Historical macro-F1 | 0.793 |
| Reviewed verdict accuracy | 18/23 |
| Reviewed reason-code accuracy | 17/23 |
| Citation precision / recall | 15/15 and 15/20 claim-line pairs |

The reviewed scores exclude one disputed pronoun. Citation scoring excludes two further claims where one line contains several assertions. These are development results; independent holdout performance is unmeasured. [Metrics, confusion matrix and failure analysis](benchmark/README.md) · [Annotation rubric](benchmark/RUBRIC.md) · [Holdout protocol](benchmark/holdout/README.md)

## Run the demo and tests locally

In an activated Python 3.12 virtual environment, run:

```sh
python -m pip install -r requirements.txt -r requirements-api-dev.txt
python -m unittest discover -s tests -v
python -m streamlit run streamlit_app.py
```

Installing the demo dependency enables the Streamlit integration tests. The demo opens with a checked example. Filter by verdict or click a citation to highlight its policy lines. Editing either input marks the displayed results as stale until you select **Check grounding** again. The app processes submissions in session memory, with limits of 12,000 policy characters, 3,000 answer characters and 30 claims per check.

For Streamlit Community Cloud, select repository `ai-engineerr/grounded-or-not`, branch `main`, entrypoint `streamlit_app.py`, and Python 3.12. The root `requirements.txt` supplies the dependency. Leave secrets empty. [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Limitations

- The deterministic rules cover a finite English vocabulary. Paraphrases, ambiguous pronouns, shared subjects, questions, quoted statements and case-sensitive identifiers can produce incorrect results.
- Scope depends on recognized actors and conditions. Unaddressed `Do not` directives apply to supported reader roles. Headings, tables, cross-references and indirect exceptions can change a rule’s meaning beyond what the checker captures.
- Exact numeric comparisons require recognized units and compatible wording. Ranges, approximate quantities, number words, currency or unit conversion, date arithmetic and differently formatted decimals may remain unresolved.
- A cited line identifies where a rule matched. Human review may still find that the excerpt fails to justify the verdict.

## REST API

The optional FastAPI service exposes the same deterministic checker to external applications. Install the API dependencies in a Python 3.12 virtual environment. Streamlit keeps its separate `requirements.txt`.

```sh
python -m pip install -r requirements-api.txt
python -m uvicorn grounded_or_not.api:app --host 127.0.0.1 --port 8000
```

`GET /health` returns service status and API version. `POST /validate` accepts JSON with `reference` and `answer` strings.

```json
{
  "reference": "Employees may export payroll data. Do not export payroll data.",
  "answer": "Employees may export payroll data."
}
```

The response includes `overall_verdict`, ordered `claims`, and `summary` counts. Each claim includes `verdict`, `confidence`, `reason`, `explanation`, and exact evidence text with `start_line` and `end_line`. The payroll example produces `PARTIAL`, `LOW`, and `CONFLICTING_POLICY` with both policy sentences cited.

The HTTP request body is limited to 20,000 bytes before JSON parsing, with HTTP 413 for larger bodies. The limit accommodates the documented field limits with normal JSON encoding. To run the API tests, install `requirements-api-dev.txt` alongside the Streamlit requirements.

The overall verdict is `UNSUPPORTED` if any claim is unsupported, `PARTIAL` if none is unsupported and one is partial, and `SUPPORTED` when every extracted claim is supported. This is an API aggregation convention, not an additional classifier decision. Requests with invalid JSON, wrong types, missing or extra fields, empty inputs, no checkable statements, more than 12,000 policy characters, more than 3,000 answer characters, or over 30 extracted claims receive HTTP 422. Unexpected failures return a generic HTTP 500 response. Request bodies and answers are never logged by application code. Uvicorn access logging is controlled when the server is launched. Standard access logs contain request metadata, while unexpected exceptions produce stack traces in server stderr under the tested Uvicorn configuration. Run with `--no-access-log` when request metadata should be suppressed, and configure stderr capture at the deployment layer. The API returns generic error bodies to clients.

A RAG application can call the API after generating a draft and before displaying it. Pass the authoritative policy version, then inspect each claim’s evidence and route problematic results to a reviewer. For example:

```python
import json
from urllib.request import Request, urlopen

payload = json.dumps({
    "reference": policy_text,
    "answer": generated_answer,
}).encode("utf-8")
request = Request(
    "http://127.0.0.1:8000/validate",
    data=payload,
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=10) as response:
    assessment = json.load(response)

if assessment["overall_verdict"] == "SUPPORTED":
    print(generated_answer)
else:
    print(assessment)  # Present citations or request human review.
```

The example assumes `policy_text` and `generated_answer` are already available in the calling application. Handle network timeouts and HTTP errors according to that application’s workflow. The API checks only supplied source text and follows the same English pattern limits described above. It does not guarantee hallucination detection or semantic correctness.
