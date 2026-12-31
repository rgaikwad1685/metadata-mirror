# Brief: Window 4 - Metadata, Lineage, Privacy and Cost Intelligence

- Feature id: w4-metadata-cost
- Building blocks: B5 (field guide, lineage, privacy + Data Explorer), B7 (cost intelligence page)
- Requested by: Ranjeet
- Written by: Orchestrator
- Date: 2026-12-31
- Gate 1 (human approval): APPROVED by Ranjeet on 2026-12-31

## Process deviation (recorded by Orchestrator)
On 2026-12-31 the Orchestrator session implemented W4 code itself, before any brief or Gate 1. That breaks the role rules. The result is local commit `458061e` on `feature/w4-metadata-cost`, not pushed, with no Snowflake writes. That commit is **unreviewed draft input, not a deliverable**. After Gate 1 the Builder owns it: the Builder must re-verify every line against this brief, keep or rework it, and write the handover. No Reviewer may score anything until a Builder handover exists.

## Problem
The Developer and Analyst personas need a readable field guide, verified object lineage and a privacy sheet. The CFO persona needs Snowflake credit consumption with honest unavailable or delayed states. None of these may present unverified lineage, privileges or synthetic values as real.

## Scope
In scope:
- Metadata extraction: databases, schemas, tables, columns, data types, column comments, object dependencies, access-policy details. Field Guide view.
- Lineage for customers, loans and payments: CSV -> Bronze -> Silver -> Gold, verified against Snowflake's recorded dependencies. Object level only.
- Privacy Sheet: sensitive columns (name, email, phone and similar), classification, masking policy, verified role privileges.
- Cost: warehouse credits, daily and monthly usage, expensive queries, query-attributed credits, idle consumption where supported, review-only recommendations.
- Offline tests, then `docs/phase4_handover.md` plus a Builder handover in this folder.

Out of scope:
- Changing warehouse settings, grants, roles, masking policies or tasks.
- Column-level lineage. Billing in currency. Window 5 and later.

## Inputs
| Object or file | Purpose | Scout findings (read-only, 2026-12-31) |
|---|---|---|
| METADATA_MIRROR.INFORMATION_SCHEMA | Tables, columns, comments, privileges | 33 objects, 285 columns, 0 column comments; FIELD_GUIDE covers 25 columns |
| SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES; SNOWFLAKE.CORE.GET_LINEAGE | Lineage verification | Readable; all requested Bronze -> Silver -> Gold edges recorded |
| SNOWFLAKE.ACCOUNT_USAGE.POLICY_REFERENCES, GRANTS_TO_ROLES | Privacy sheet | Readable; 0 policies; only grantee SYSADMIN_CHILD (OWNERSHIP) |
| SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY, QUERY_ATTRIBUTION_HISTORY | Cost | Readable; attribution lags about 3 h (documented up to 8 h) |
| SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY | Metered and idle credits | NOT authorized for SYSADMIN_CHILD; needs USAGE_VIEWER (admin grant) |
| GOLD.FACT_LOANS / FACT_PAYMENTS / FACT_REVENUE (as requested) | Lineage targets | Do not exist. Real objects: GOLD.FACT_LOAN, GOLD.FACT_PAYMENT, GOLD.MONTHLY_REVENUE |
| docs/phase3_handover.md | Requested input | Does not exist; W3 handover is multiagent/work/w3-silver-gold-trust/handover.md |

## Deliverables
| # | Deliverable | Location |
|---|---|---|
| 1 | Metadata, lineage and privacy service | services/metadata_service.py; snowflake/05_metadata.sql (seed rows only) |
| 2 | Cost views and service | snowflake/08_cost_analysis.sql; services/cost_service.py |
| 3 | Pages and cost agent context (Dev 3 owned, in scope by human request) | pages/2_Data_Explorer.py, pages/4_Cost_Intelligence.py, agents/cost_agent.py |
| 4 | Tests | tests/ |
| 5 | Phase handover and Builder handover | docs/phase4_handover.md; multiagent/work/w4-metadata-cost/handover.md |

## Acceptance criteria
- AC1: Field Guide lists every live column with type and nullability; descriptions only from FIELD_GUIDE or column comments, otherwise NOT_DOCUMENTED (check: pytest + live INFORMATION_SCHEMA query)
- AC2: Each pipeline edge is VERIFIED against OBJECT_DEPENDENCIES, LOAD_EDGE for files, or NOT_FOUND; requested names mapped to real objects; no column lineage (check: pytest + live dependency query)
- AC3: Privacy Sheet shows classification, masking policy and direct grants for name, email, phone (and PAN, DOB); a failed lookup shows Unknown, never "None"; no claim about who can view beyond verified grants (check: pytest + live policy/grant queries)
- AC4: Attributed daily and monthly credits, top warehouses and expensive queries come from ACCOUNT_USAGE; credits are labeled as consumption, not billing (check: live read-only queries + pytest)
- AC5: Metered and idle credits show UNAVAILABLE when not authorized, and DELAYED beyond documented latency; never demo or zero (check: pytest + live probe)
- AC6: Recommendations are review-only; no SQL or code alters warehouses or grants (check: pytest scan of 08 and services)
- AC7: Not connected -> labeled demo; connected query error -> UNAVAILABLE (check: pytest, AppTests for pages 2 and 4)
- AC8: Full offline suite green with DEMO_MODE=true (check: pytest summary)

## Constraints
- Standards: `multiagent/AGENTS.md` 1 to 9
- Session: SYSADMIN_CHILD, secondary roles NONE, COMPUTE_WH_XS; no role, warehouse or connection switching beyond those two USE statements
- Snowflake: read-only. Deploying 05/08 needs a separate explicit human approval after review. No grants, no ALTER WAREHOUSE.
- Must not change: Bronze, Silver, Gold objects; W3 files; scorecards; rubric
- Commit only on feature/w4-metadata-cost locally; no push unless the human approves

## Human decisions recorded (after scorecard loop 1, 2026-12-31, Ranjeet)
| ID | Finding | Decision | Consequence |
|---|---|---|---|
| D1 | F1 MAJOR | Fix | Builder corrects AC2 evidence to 10 edges = 7 object edges VERIFIED + 3 LOAD_EDGE in handover.md and docs/phase4_handover.md |
| D2 | F2 MAJOR | Fix | Builder adds GOVERNANCE.FIELD_GUIDE seed rows in 05_metadata.sql for the columns of V_QUERY_CREDITS_DAILY, V_EXPENSIVE_QUERIES, V_USAGE_FRESHNESS and the section 2 views. File change only; no deploy |
| D3 | F3 MAJOR | Fix | Builder adds a non-destructive rollback section to handover.md and docs/phase4_handover.md for the 05 seed rows, the 08 views and the loop commits |
| D4 | F4 MINOR | Accepted in writing | Window and LIMIT values in services/cost_service.py may be int-validated, clamped values formatted into SQL for this feature (tested). Exception to AGENTS.md standard 4 wording for w4-metadata-cost only; all user-supplied strings must still be bound |
| D5 | F5 MINOR | Fix with D1 | docs/phase4_handover.md must agree with handover.md that V_QUERY_CREDITS_DAILY was run |
| D6 | F6 MINOR | Fix | Builder includes the untracked brief.md and scorecard.md in the loop 2 local commit without editing scorecard.md |

T5 stays separate: deploying 05 and 08 section 1, and the admin USAGE_VIEWER grant, need explicit human approval after loop 2 passes.

## Task plan
| Task | Role | Depends on | Status |
|---|---|---|---|
| T1 | Builder (Dev 2): re-verify or rework the draft commit 458061e (metadata, lineage, privacy, cost) against AC1 to AC8 | Gate 1 | TODO |
| T2 | Builder (Dev 3): review/adjust pages 2 and 4 and cost_agent | T1 | TODO |
| T3 | Builder: handover.md in this folder + docs/phase4_handover.md | T2 | TODO |
| T4 | Reviewer (new chat): scorecard.md | T3 | TODO |
| T5 | Human: approve deployment of 05/08 section 1; admin USAGE_VIEWER grant | T4 PASS | TODO |
