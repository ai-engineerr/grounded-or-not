# Grounded or Not

Grounded or Not checks individual claims in an AI-generated answer against a plain-text policy. It reports a verdict, a confidence label, a reason code, and verbatim evidence excerpts with 1-based policy line numbers when evidence is available.

## Installation and usage

Use Python 3.10 or later. From the project root, run the module directly. There are no packages to install, API keys to configure, or network calls.

```sh
python -m grounded_or_not --policy examples/leave/policy.txt --answer examples/leave/answer.txt
python -m grounded_or_not --policy examples/expenses/policy.txt --answer examples/expenses/answer.txt
python -m grounded_or_not --policy examples/access/policy.txt --answer examples/access/answer.txt
```

For the full test suite, use an activated Python 3.12 virtual environment and install the demo requirements first. The Streamlit integration tests otherwise skip when Streamlit is unavailable.

```sh
python -m pip install -r requirements.txt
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

## Evaluation benchmark

From the repository root, run the standard-library benchmark. The optional dataset argument accepts the same JSON schema.

```sh
python -m grounded_or_not.evaluate
python -m grounded_or_not.evaluate --dataset benchmark/cases.json
```

The benchmark contains nine hand-authored policy/answer pairs and 24 annotated claims. Each annotation gives the answer text, expected verdict, policy line numbers, and a rationale. Empty reference lists indicate missing support. The cases cover exact grants, decimal rates, reversed polarity, subgroup exceptions, missing qualifiers, compound duties, paraphrases, ambiguous referents, case-sensitive identifiers, and sentence boundaries. These are diagnostic scenarios with a single set of author labels. They provide no estimate of accuracy on unseen organizational policies.

**Method.** For classification, the runner gives each annotated claim to the production retrieval and classification functions. This isolates verdict quality from segmentation, while retaining retrieval failures. For extraction, it calls the production claim extractor and matches exact claim strings within each answer, counting repeated strings by occurrence. Ordering does not affect this measure. Pipeline precision and recall count a success only when the extracted text and verdict both match. Strict matching can penalize harmless boundary or formatting differences.

**Measured baseline.** Accuracy was 19/24 (79.17%). Macro-F1 was 0.793, the unweighted mean across the three verdicts. Each matrix row below is a gold class, and each count column is a predicted class.

| Gold verdict | SUPPORTED | PARTIAL | UNSUPPORTED | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SUPPORTED | 8 | 0 | 2 | .889 | .800 | .842 |
| PARTIAL | 0 | 4 | 2 | 1.000 | .667 | .800 |
| UNSUPPORTED | 1 | 0 | 7 | .636 | .875 | .737 |

Precision measures how often predictions of a verdict are correct. Recall measures how often the checker recognizes that gold verdict. F1 is their harmonic mean. The report uses zero for an undefined rate. Extraction matched 22 of 24 gold claims among 23 outputs. End to end, 17 gold claims received both the correct boundary and verdict (73.91% precision, 70.83% recall).

**Failure analysis.** The JSON report lists every misclassification as a false positive for its predicted class and a false negative for its expected class. Compare its gold rationale and lines with the ranked retrieved passages, cited evidence, and classifier explanation. Suggested improvements are diagnostic hypotheses. Retrieval can find the right passage even when the verdict rule fails.

- Case folding equates two different recovery codes and produces a false SUPPORTED verdict. Identifier-aware comparison would preserve significant casing.
- The compound patterns miss a supported log-export clause combined with an unestablished notification duty. They also miss the supported retention detail in a claim that adds encryption. A scoped component parser could retain the supported portions.
- The baseline misses the notification/contact paraphrase and the equivalent daily and 24-hour intervals. Each calls for a separate equivalence test.
- A lowercase sentence opening merges two duties into one extracted claim. Both receive correct verdicts when assessed separately.

The evaluation runner uses the same extractor, policy index, and classifier as the CLI and UI. It adds no deployment dependency. A future semantic retriever could return ranked source passages through the existing candidate interface and be compared against this baseline using the same frozen annotations. A future judge could consume those passages and return an assessment with citations, with separately measured evidence quality, cost, and reproducibility. The current classifier remains deterministic, and its confidence labels are not calibrated probabilities.

### Reviewed development diagnostics

The default evaluation command emits four named sections. Historical development retains the original 19/24 verdict score, including the disputed pronoun. Reviewed development excludes that claim and measures verdict accuracy (18/23) and exact policy-based reason-code accuracy (17/23) separately. The weeks-versus-days claim gets the verdict right but returns missing evidence for a contradiction.

Citation precision is the number of correctly cited claim/line pairs divided by all cited pairs (15/15). Recall divides the same numerator by all required pairs (15/20). The runner compares gold lines with the classifier’s final citations, unions overlapping ranges per claim, and scores 21 claims. Empty/empty pairs contribute no artificial credit. A zero denominator yields JSON null. Two recovery-code annotations have multiple assertions on a single line and are excluded from citation scoring. Line-level precision cannot establish semantic correctness. The report lists verdict, reason and citation errors independently.

Four hand-authored paraphrase pairs are reported separately, including a synonym control. Two changed verdict and three changed reason. These targeted probes and the reviewed subset remain development diagnostics. The holdout section reports zero cases and no score. See the [annotation rubric](benchmark/RUBRIC.md) and [holdout intake format and review procedure](benchmark/holdout/README.md).

An unaddressed directive beginning with `Do not` is interpreted as a prohibition for the supported policy-reader roles, including employees. Its action and conditions must match the claim under the ordinary comparison rules. Audience changes in headings, implicit addressees outside the supported roles, and indirect commands may remain unresolved.
