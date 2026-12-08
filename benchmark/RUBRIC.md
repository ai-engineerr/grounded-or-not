# Policy grounding annotation rubric

Read the complete policy and answer before consulting any prediction. Segment the answer into checkable assertions and record their exact text. Preserve shared conditions, subjects and negation. A conjunction may be one scored claim. Treat questions as context. Resolve references using the answer in order and the policy. If reasonable readings change the verdict, mark the claim disputed, record both readings and exclude it from reviewed metrics.

| Verdict and reason | Decision |
| --- | --- |
| SUPPORTED / MATCH | Every material detail follows, including actor, modality, quantity, unit and conditions. A faithful paraphrase qualifies. |
| UNSUPPORTED / CONTRADICTION | A policy rule directly conflicts with a detail. A contradicted conjunct defeats the conjunction. Identify the incompatible propositions and their scope. |
| UNSUPPORTED / MISSING_EVIDENCE | The policy establishes no material support and supplies no contradiction. Sharing terminology is insufficient. |
| PARTIAL / QUALIFICATION | A benefit or action is grounded, but a material prerequisite or eligibility restriction is missing. |
| PARTIAL / EXCEPTION | A broadly stated claim matches a general rule but omits a narrower exception. Read the policy as a whole even if the answer quotes the general rule verbatim. |
| PARTIAL / MIXED_COMPONENTS | At least one conjunct is grounded and another is unestablished, with no contradicted conjunct. |
| PARTIAL / CONFLICTING_POLICY | Applicable passages give incompatible rules without clear precedence. Cite both and explain the conflict. |

A prohibition applies to a covered subgroup unless a more specific rule grants an exception. A permission alone does not establish an obligation. Distinct conditions can make apparently opposing rules compatible. Document the ordinary contextual reading when paraphrase equivalence matters.

Record the minimum set of 1-based policy lines needed to establish the decision, including qualifications, exceptions and contradictions. For mixed components cite the grounded component. Use an empty set for pure absence of evidence. If alternate proofs or multiple statements on one line make a unique line target unreliable, record a citation limitation and omit that item from both citation denominators. Exact line agreement measures location; it cannot certify the interpretation of the passage.

## Development adjudication

The historical file and its 24 labels are frozen. The review overlay identifies annotations by case ID and exact claim text. It records policy-based reason categories and explicit exclusions. In ambiguous-identity, singular “they” can refer to the supervisor mentioned by the preceding answer sentence; plural “they” can refer to the employees. Supervisor eligibility changes the verdict. The historical score retains the original label, while the reviewed score excludes this claim. The other 23 decisions are a reviewed development subset. The review follows exposure to baseline results and has no independent second-rater agreement statistic.
