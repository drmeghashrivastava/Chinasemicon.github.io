---
name: research-data-verification
description: Verify and audit observations in the semiconductor research database against their original sources. Use after a batch of data has been collected, before exporting or publishing results, or when a figure looks doubtful.
---

# Research data verification and auditing

Never verify a value you extracted yourself. The auditor has read-only access: it writes results to a CSV file outside the project, and the main session records them. Corrections are left to the collector.

1. Run `csemi audit`. Report every error first.
2. List the work: `csemi sql "SELECT * FROM current_observations WHERE verification_status = 'unverified'"`.
3. For each observation, open the archived original, or fetch it again if it is missing. Do not rely on `text_original`.
4. Check all of the following:
   - the value, digit by digit
   - the unit, and 万 against 亿
   - the period, and whether it is cumulative
   - the column: current or prior year, restated or not
   - the scope: consolidated, segment or market definition
   - the definition against `variables.csv`
   - the publication date
5. List missing observations, and say whether the source or the collection has the gap.
6. Look for an independent source for important figures. Common origin is not corroboration: UN Comtrade and China Customs are one source.
7. Write the result to the CSV file (`observation_id, status, note, evidence_observation_id`). The note says what was compared and where, for example "p.10 table 1, matches; unit 元".

Main session: check that `git status` shows no change made by the auditor, review the file, then run `csemi verify-batch FILE --checker data-verifier`.

| Status | When |
|---|---|
| `source_checked` | All checks pass against the original |
| `corroborated` | An independent source also agrees; give `--evidence` |
| `flagged` | Unclear definition, unresolved difference or source unavailable |
| `rejected` | The observation is wrong |

**Coverage:** check every value from OCR or manual entry, every value used in a headline finding, and every audit warning. For other batches, check a random sample of at least 10% and no fewer than 20. If any sampled value is wrong, check the whole batch.

**Report:** number checked, passed, flagged and rejected, the kinds of error found, and what was not checked.
