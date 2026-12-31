# Release notes: w4-metadata-cost

- Release agent run: 2026-12-31 19:43
- Branch: feature/w4-metadata-cost
- PR: opened from this branch into main; URL recorded in status.md (Release line)
- Scorecard that passed the gate: loop 2, score 10/10 (no BLOCKER, no open MAJOR)

Scope: B5 field guide, verified object lineage and privacy sheet (Data Explorer); B7 cost intelligence (Cost Intelligence page). Loops: loop 1 scored 8/10 PASS with MAJOR F1 to F3 (plus MINOR F4 to F6), sent back by human decision; loop 2 scored 10/10 PASS. Commits: 458061e (Orchestrator draft, re-verified by the Builder), e62de05 (Builder loop 1), 1ef4a3f (Builder loop 2).

## What changes
| File or Snowflake object | Change |
|---|---|
| services/metadata_service.py | altered: field guide, lineage verification (VERIFIED / LOAD_EDGE / NOT_FOUND), privacy sheet with direct grants |
| services/cost_service.py | altered: attributed credits, expensive queries, freshness, UNAVAILABLE / DELAYED states, review-only recommendations |
| agents/cost_agent.py | altered: USER_NAME and QUERY_PREVIEW dropped from AI context |
| pages/2_Data_Explorer.py | altered: Field Guide, Lineage, Privacy Sheet |
| pages/4_Cost_Intelligence.py | altered: cost page with demo labels and UNAVAILABLE states |
| snowflake/05_metadata.sql | altered (seed rows only, NOT deployed): GOVERNANCE.FIELD_GUIDE 32 rows for AUDIT cost views; GOVERNANCE.LINEAGE_MAP 2 lookup edges; GOVERNANCE.PRIVACY_CLASSIFICATION 10 rows for SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS |
| snowflake/08_cost_analysis.sql | altered (NOT deployed): section 1 views AUDIT.V_QUERY_CREDITS_DAILY, V_EXPENSIVE_QUERIES, V_USAGE_FRESHNESS; section 2 views AUDIT.V_WAREHOUSE_CREDITS_DAILY, V_CORTEX_CREDITS_DAILY (need USAGE_VIEWER) |
| tests/test_metadata_cost.py | new: 96 tests |
| docs/phase4_handover.md | new: phase handover with rollback section |
| multiagent/work/w4-metadata-cost/* | new: brief, handover, scorecard, status, these release notes |

No Snowflake object changes on merge. 05 and 08 change Snowflake only when the human runs them at T5.

### Acceptance criteria (scorecard loop 2)
| AC | Result | Evidence |
|---|---|---|
| AC1 Field Guide | PASS | 285 live columns, 0 comments; every 08 view column has a FIELD_GUIDE seed (32 of 32 tests) |
| AC2 Lineage | PASS | 10 edges = 7 VERIFIED (of 49 recorded dependencies) + 3 LOAD_EDGE; edge-count test |
| AC3 Privacy Sheet | PASS | 0 masking policies, 15 PII columns, SYSADMIN_CHILD OWNERSHIP only; failed lookup shows Unknown |
| AC4 Attributed credits | PASS | QUERY_ATTRIBUTION_HISTORY readable; labeled consumption, not billing (Nov 50.90, Dec 18.26) |
| AC5 Metered and idle | PASS | WAREHOUSE_METERING_HISTORY not authorized; UNAVAILABLE / DELAYED tests green |
| AC6 Review-only | PASS | Scan tests green; no ALTER WAREHOUSE or GRANT |
| AC7 Demo / error modes | PASS | AppTests pages 2 and 4, demo and connected-error |
| AC8 Offline suite | PASS | 205 passed, 6 skipped |

### Human decisions
- D1 (F1): fix AC2 evidence to 7 VERIFIED + 3 LOAD_EDGE. Done.
- D2 (F2): FIELD_GUIDE seed rows for the AUDIT cost views, file only. Done.
- D3 (F3): non-destructive rollback section. Done.
- D4 (F4): int-validated, clamped window and LIMIT values may be formatted into SQL for this feature; strings stay bound. Accepted.
- D5 (F5): docs/phase4_handover.md agrees V_QUERY_CREDITS_DAILY was executed. Done.
- D6 (F6): brief.md and scorecard.md committed unedited. Done.

## Tests that ran
- pytest: `205 passed, 6 skipped in 14.37s` (DEMO_MODE=true, Release run 2026-12-31)
- Reviewer independent checks: 13 run, see scorecard loop 2

## Deployment (human, after merge)
1. `git pull` on main
2. T5, only with separate explicit human approval, in session SYSADMIN_CHILD, secondary roles NONE, COMPUTE_WH_XS:
   - `snow sql -f snowflake/05_metadata.sql` (seed MERGE rows)
   - `snow sql -f snowflake/08_cost_analysis.sql`, section 1 only (V_QUERY_CREDITS_DAILY, V_EXPENSIVE_QUERIES, V_USAGE_FRESHNESS)
   - Section 2 only after an admin grants USAGE_VIEWER
3. No quality check change in this release; `CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS();` is optional regression only
4. `streamlit run app.py` and open Data Explorer (page 2) and Cost Intelligence (page 4)

## Rollback
1. Code: `git revert -m 1 <merge sha>` on a new branch and open a PR (never push to main directly).
2. 05 seed rows (only if T5 ran): keyed DELETEs from handover.md Rollback step 1 (FIELD_GUIDE 32, LINEAGE_MAP 2, PRIVACY_CLASSIFICATION 10). Pre-Window 4 rows untouched.
3. 08 views (only if T5 ran): re-run `git show 61dc9d6:snowflake/08_cost_analysis.sql`. Exact pre-T5 state needs DROP VIEW of the Window 4 AUDIT views, human only (F7).
4. Data: no table data changes in this release; Time Travel not required.

## Open MINOR findings carried forward
- F7 (C5): exact pre-T5 rollback needs DROP VIEW of the Window 4 AUDIT cost views; human decides at T5 whether that is acceptable.
- F8 (C3): FIELD_GUIDE descriptions for 08 section 2 (V_WAREHOUSE_CREDITS_DAILY, V_CORTEX_CREDITS_DAILY) are from SQL and docs only; V_CORTEX_CREDITS_DAILY.SERVICE_TYPE "to be confirmed". Verify after USAGE_VIEWER.

### Known limits
- 05 and 08 not deployed; connected Cost page shows UNAVAILABLE until 08 section 1 is deployed.
- Metered and idle credits UNAVAILABLE until USAGE_VIEWER is granted.
- Privacy access is direct grants only; no user-level visibility claim.

### T5 follow-ups (human)
- Approve and run 05 and 08 section 1.
- Admin grant of USAGE_VIEWER; then deploy 08 section 2 and resolve F8.
- Decide F7 (DROP VIEW as a manual rollback step).
