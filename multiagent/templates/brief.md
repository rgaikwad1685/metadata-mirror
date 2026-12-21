# Brief: <feature name>

- Feature id: <short-kebab-id>
- Building blocks: <B1 to B9 from the orchestrator skill>
- Requested by: <human>
- Written by: Orchestrator
- Date: <YYYY-MM-DD>
- Gate 1 (human approval): PENDING | APPROVED by <name> on <date>

## Problem
<One paragraph: which Finova persona (Developer, Analyst, CFO) needs what, and why.>

## Scope
In scope:
- <item>

Out of scope:
- <item>

## Inputs
| Object or file | Purpose | Scout findings |
|---|---|---|
| <METADATA_MIRROR.SCHEMA.TABLE or path> | <why it is needed> | <row count, key, null rates, notes, or "does not exist yet"> |

## Deliverables
| # | Deliverable | Location |
|---|---|---|
| 1 | <SQL script, service function, page, agent, test, doc> | <path or object> |

## Acceptance criteria
Each criterion must be checkable with a query, a pytest test or an AppTest smoke run.
- AC1: <criterion> (check: <query or test>)

## Constraints
- Standards: `multiagent/AGENTS.md` 1 to 9
- Warehouse: from `.env`, X-Small
- Must not change: <objects or files>

## Task plan
| Task | Role | Depends on | Status |
|---|---|---|---|
| T1 | Builder | Gate 1 | TODO |
