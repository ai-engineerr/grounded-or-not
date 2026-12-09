# Independent holdout intake

No independent holdout has been collected. Reserve this directory for fresh, permission-cleared policies, answers and annotations. Do not copy development examples, generate from classifier templates, or consult predictions during annotation.

## Format

Use a UTF-8 JSON document with a string dataset version, a frozen revision identifier, provenance and an array named cases. Each case has a unique id, policy, answer and claims. Each claim has exact text, verdict, reason, rationale, required_lines (unique 1-based integers), citation_limitation (nullable string), status (agreed or disputed), and adjudication notes. A disputed claim can have null verdict and reason; preserve proposed readings in the notes. For an agreed missing-evidence label use an empty required_lines array. For unscorable citations use null and a written limitation. Use the categories in the [annotation rubric](../RUBRIC.md).

## Procedure

1. Recruit an author unfamiliar with the fixtures, alias table and predictions. Record the source or authorship of each policy and answer, with permission to evaluate it. Separate policy families across development and holdout sets.
2. Have two reviewers independently annotate from the policy and answer using the rubric. Preserve both first-pass annotations and record disagreements; a reviewer resolves them with a written policy-based rationale. Keep unresolved items disputed.
3. Check for overlap with development material before freezing. Record the rubric version, dataset revision, reviewer identifiers and freeze date without publishing private personal details.
4. Freeze the annotations before the first baseline run. Keep results separate from development and paraphrase diagnostics. Report disputed and citation-unscorable counts. Retire evaluated cases from future blind evaluations if they influence subsequent changes.

The bundled runner scores the frozen development format. Holdout ingestion and independent scoring await a reviewed dataset.
