# Scorecard: <feature id>, loop <n>

- Reviewer: Reviewer agent (read-only session)
- Handover reviewed: loop <n>, <date>
- Rubric version: multiagent/templates/rubric.md <date>

## Scores
| Criterion | Score (0 to 2) | Reason, with evidence |
|---|---|---|
| C1 Correctness | | |
| C2 Tests and data quality | | |
| C3 Standards | | |
| C4 Security and governance | | |
| C5 Cost and operability | | |
| **Total** | **/10** | |

## Findings
| Id | Severity | Criterion | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| F1 | BLOCKER / MAJOR / MINOR | C1 | | `<query or file:line>` | |

## Independent checks run
Checks the reviewer ran itself, not copied from the handover.
| Check | Query or command | Result |
|---|---|---|
| pytest | `pytest -q` | |
| | | |

## Gate decision
- Rule: total at least 8 and no BLOCKER
- Decision: PASS | FAIL
- Next: Release | back to Builder with F<ids> | escalate to human (loop 3 reached)
