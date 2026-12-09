# Evaluation methodology and results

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

Four hand-authored paraphrase pairs are reported separately, including a synonym control. Two changed verdict and three changed reason. These targeted probes and the reviewed subset remain development diagnostics. The holdout section reports zero cases and no score. See the [annotation rubric](RUBRIC.md) and [holdout intake format and review procedure](holdout/README.md).
