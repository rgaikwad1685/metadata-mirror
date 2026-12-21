# Review rubric (fixed per project; only a human changes it)

Score each criterion 0, 1 or 2. Total is out of 10. Every score needs a written
reason with evidence. Standards numbers refer to `multiagent/AGENTS.md`.

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| C1 Correctness | An AC fails, or numbers disagree with an independent query | All ACs pass but edge cases are unchecked (nulls, duplicates, orphans, empty results) | All ACs pass and the reviewer's own reconciliation from SILVER matches |
| C2 Tests and data quality | No tests for new logic | Tests exist but only cover the happy path, or a new data rule has no quality check | Unit/AppTest coverage for each AC, a quality check in `06` for each new data rule, `pytest` green |
| C3 Standards | SQL in pages or agents, or breaks layer/folder rules (standards 1, 2, 7) | Minor deviations, or sync points (standard 8) not updated | Follows standards 1 to 9; new columns documented in `05_metadata.sql` field guide |
| C4 Security and governance | PII sent to Cortex, credentials in code, user input formatted into SQL, or a destructive statement | Correct but new sensitive columns not in `PRIVACY_CLASSIFICATION` | Bind params only, PII classified and kept out of prompts, demo values labeled (standards 4 to 6) |
| C5 Cost and operability | Unbounded scans in the app, new schedules or warehouses, or no rollback | Works but queries are not bounded or the page breaks without Snowflake | Bounded queries (`LIMIT`, date filters), page works in demo mode, rollback described in the handover |

## Severity guide
- **BLOCKER**: wrong numbers, PII exposed, tests red, invented data shown as real, a destructive statement. The gate fails whatever the score.
- **MAJOR**: missing evidence, missing tests, standards broken. Fix it, or a human accepts it in writing.
- **MINOR**: style and wording. Optional.

## Gate
Pass when the total is at least 8 and there is no BLOCKER. Maximum 3 loops, then escalate to the human.

## Calibration
Score what the evidence shows, not what the handover claims. If you cannot verify a
claim, score it as unverified (0 or 1) and raise a MAJOR finding.
