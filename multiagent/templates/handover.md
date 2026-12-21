# Handover: <feature id>, loop <n>

- From: Builder
- To: Reviewer (then Release)
- Date: <YYYY-MM-DD HH:MM>
- Brief version read: <date or commit>
- Scorecard addressed: <none, or scorecard loop n-1>

## Summary
<Three lines at most: what was built and its current state.>

## Changes
| File or object | Change | Why (AC or finding id) |
|---|---|---|
| <path> | added / modified / removed | <AC1, F2> |

## Evidence
| AC or finding | How verified | Result |
|---|---|---|
| AC1 | `<query or command>` | <numbers, PASS or FAIL> |

Test run summary: `<pytest summary line, for example 34 passed in 2.1s>`
Quality checks: `<CALL AUDIT.RUN_QUALITY_CHECKS() result, or "not applicable">`

## Findings addressed from the previous scorecard
| Finding id | Action taken | Evidence |
|---|---|---|
| <F1> | <fix> | <proof> |

## Known issues and open questions
- <issue, or "None">

## How to verify (for the reviewer)
1. <step a reviewer can run cold, without asking the builder>

## Do not touch
- <files or objects the next agent must not change>
