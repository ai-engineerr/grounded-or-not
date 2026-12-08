# Grounded or Not

Grounded or Not checks individual claims in an AI-generated answer against a plain-text policy. It reports a verdict, a confidence label, a reason code, and verbatim evidence excerpts with 1-based policy line numbers when evidence is available.

## Installation and usage

Use Python 3.10 or later. From the project root, run the module directly. There are no packages to install, API keys to configure, or network calls.

```sh
python -m grounded_or_not --policy examples/leave/policy.txt --answer examples/leave/answer.txt
python -m grounded_or_not --policy examples/expenses/policy.txt --answer examples/expenses/answer.txt
python -m grounded_or_not --policy examples/access/policy.txt --answer examples/access/answer.txt
python -m unittest discover -s tests -v
```

Supply UTF-8 text files. For best results, separate headings and paragraphs with blank lines, use bullets or complete sentences for separate statements, and keep qualifiers in the same sentence as the rule they govern. Wrapped lines within a sentence are supported. Successful runs exit with code 0 regardless of the verdicts. Invalid arguments, unreadable files, invalid UTF-8, empty inputs, and answers without checkable statements exit with code 2 and a diagnostic on stderr.

## Verdicts and confidence

| Verdict | When it applies |
| --- | --- |
| SUPPORTED | The statement or all recognized components match the policy after normalization. |
| PARTIAL | The policy covers the action with a different scope or condition, gives a conflicting rule for a narrower scope, contains conflicting passages, or supports only some components of a compound claim. |
| UNSUPPORTED | The rule finds an explicit contradiction in the same scope and conditions or a prohibition that covers the claim, or it finds insufficient matching evidence. The output distinguishes these as CONTRADICTION and MISSING_EVIDENCE. |

Confidence describes the strength of the rule that fired. HIGH indicates a normalized match or an explicit contradiction under an applicable rule. MEDIUM reflects scope or condition differences, narrower exceptions, or mixed results without a low-confidence component. LOW reflects missing evidence, inconsistent policy passages, or mixed results with an unresolved component. These labels are rule outcomes rather than calibrated probabilities.

## Design decisions

- **Segmentation.** Extract sentences and bullets in answer order and retain policy excerpts with exact source text, including internal line breaks. Split compounds when both clauses match the supported actor, modal, verb, and object patterns and there is no detected shared qualifier. A contradicted component makes the conjunction UNSUPPORTED. A supported component alongside an unresolved one makes it PARTIAL.
- **Retrieval.** Rank every passage with overlapping normalized terms. Break ties by document order. Pass only the original passages and locations to the classifier. Retaining lower-ranked candidates lets the classifier inspect competing rules and exceptions.
- **Classification.** Match normalized wording using a small, explicit alias list. Compare recognizable subjects, predicates, quantities, polarity, and conditions. An exact quantity difference needs matching wording and units, within matching scope and conditions. For the same action, a permission conflicts with an explicit prohibition expressed with may not or must not. A general prohibition covers recognized subgroups. A matching, more specific grant can supply an exception. Conditional clauses are compared as text.
- **Evidence.** Each rule selects its first applicable passage in retrieval order. HIGH describes the strength of that surface rule and depends on the accuracy of segmentation and normalization. Report both passages when a direct match and a conflicting exception are found. Missing evidence carries no excerpt.

## Example cases

| Case | Policy and answer demonstrate | Expected verdicts in answer order |
| --- | --- | --- |
| Leave | Paraphrased entitlement, omitted probation qualifier, and an incorrect seasonal entitlement | SUPPORTED, PARTIAL, UNSUPPORTED |
| Expenses | Conditional mileage claim, swapped decimal digits, a negated permission, and an unmentioned benefit | SUPPORTED, UNSUPPORTED, UNSUPPORTED, UNSUPPORTED |
| Access | A narrower exception to a general rule, a wrapped legal-hold exception, and a compound claim with an unresolved component | PARTIAL, PARTIAL, PARTIAL |

## Limitations

The tool compares English text patterns. Unrecognized paraphrases, pronouns, implicit subjects, bullets that inherit requirements from headings, cross-references, tables, and exceptions stated indirectly can cause missed or incorrect verdicts. The recognized eligibility modifiers, qualifier markers, and negation forms are finite. Shared subjects and complex conjunctions may be assessed as a single statement. Even a close match can require human review when a policy mixes permissions and obligations or uses ambiguous wording.

Numeric comparisons cover a single exact Arabic numeral in matching wording and units. Ranges, thresholds, inequalities, currency conversion, unit conversion, number words, and date arithmetic are outside the numeric inference rules. The exact-amount rule recognizes selected time and money units and the dollar, pound, and euro symbols with identical units and wording. Approximate amounts and team identifiers receive no numeric inference. Identically worded ranges can still match as text. Values that differ only in formatting, such as 0.50 and 0.5, can remain unresolved. A MISSING_EVIDENCE result means the matching rules found insufficient evidence in the supplied policy.

Policy questions with a question mark or a recognized interrogative opening are excluded. An adjacent qualifier beginning with a recognized phrase such as `Only after` stays with its sentence in the same paragraph. Blank lines and bullets delimit separate passages. Exact text matches can still be sensitive to language outside the controlled patterns, including quoted or hypothetical statements and case-sensitive identifiers.

## Interactive demo

Use Python 3.12 in a virtual environment. From the repository root, install the demo dependency and start Streamlit.

```sh
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open the local URL printed by Streamlit. Paste a policy and answer, or select a case and click **Load example**, then click **Check grounding**. The demo accepts up to 12,000 policy characters, 3,000 answer characters, and 30 claims per check. The app processes submissions in session memory and does not log, cache, or save them. The CLI runs independently with the Python standard library.

### Streamlit Community Cloud

Once the demo files are available on GitHub, open your Community Cloud workspace and choose **Create app**. Select repository `ai-engineerr/grounded-or-not`, branch `main`, and entrypoint `streamlit_app.py`. Select Python 3.12 under advanced settings, leave secrets empty, and deploy. Community Cloud installs the root `requirements.txt`. Verify public access by opening the app URL in a signed-out browser. [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
