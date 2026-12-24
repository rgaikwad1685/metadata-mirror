# Brief: Window 3 - Silver, Gold and Financial Data Trust

- Feature id: w3-silver-gold-trust
- Building blocks: B3 -> B4 -> narrowly scoped B5 contract sync -> B6, sequentially
- Requested by: Dev 2 (Governance and Trust)
- Written by: Orchestrator
- Date: 2026-12-23
- Gate 1 (human approval): APPROVED (Ranjeet, 2026-12-24)
- Human decision: Hold Gate 1 (2026-12-23). Decisions D1 to D8 recorded by Ranjeet on 2026-12-24; revised brief awaiting explicit Gate 1 approval.
- Implementation readiness: READY FOR GATE 1 REVIEW (all decisions recorded; see "Human decisions recorded")
- Publication update (2026-12-24): the human authorized an Aviral-named branch, commit, push and requested merge for these planning files only. This supersedes the earlier no-publication restriction below, not the Gate 1 hold or implementation restrictions. The repository's human-only merge rule still requires resolution; publication is not delivery-gate approval.

## Problem
Finova's Developer, Analyst and CFO personas need traceable Silver cleansing, reconciled Gold metrics and a trust assessment that cannot hide missing evidence or critical failures. The existing scripts provide typed/deduplicated views, collections KPIs and a four-dimension score. They do not implement revenue, financial reconciliation, record-level failure reporting, the requested five weights, score bands or Not evaluated. Existing payment fields cannot establish successful interest and late-fee receipts separately from principal. This brief describes the gaps and a proposed implementation sequence; it neither invents financial rules nor authorizes deployment.

## Scope
In scope for this session:
- Read the required project documents, inspect the implementation/tests, attempt read-only access verification and prepare this brief and the append-only status log.
- Define responsibilities, contracts, measurable acceptance criteria, blockers and human decisions for Window 3.
- Stop at Gate 1. No Builder, Reviewer or Release work is started.

Proposed future implementation scope, only after explicit approval of permissions and decisions:
- B3: Silver normalization, typed-value validation, deterministic duplicate disposition and traceable exceptions.
- B4: financial metric contracts and reconciliation. Revenue is successful interest payments plus successful late fees only; principal repayments are excluded. Numeric revenue remains blocked without authoritative source classifications.
- B5 dependency only: field guide, lineage/privacy and existing trust-definition sync for changed Window 3 contracts. No broader governance or AI build.
- B6: quality results, failed-record evidence, reconciliation, five-dimension scoring, bands, Not evaluated and persistent critical-failure visibility.
- Offline negative fixtures and independently reproducible checks; no corruption of shared Bronze for demonstrations.

Out of scope / not authorized:
- Changes to any shared Snowflake object, including AUDIT writes and calls to RUN_QUALITY_CHECKS.
- Application/source/SQL/test/document edits outside this brief and status during this session. Services are application source too.
- Bronze reload, stage upload, source regeneration, grant changes, new/resized warehouses, schedules or automation.
- Shared Word document, rubric edits, branches, commits, pushes, PRs, release activity or Window 4.
- Pages, connection helper and agent changes: record dependencies only. Their implementation requires explicit separate scope and Dev 3 ownership; no Window 4 work is initiated.

## Inputs
All seven requested documents and the brief/status templates were read. No existing feature work or scorecard was found before this session. A discovery scout created an initial draft; this merged brief supersedes its unsupported inferences. Two further read-only scouts examined Silver/Gold and trust/test contracts independently within the inspection step; no project phases ran in parallel.

### Step 1: access evidence and limitations
The active connection initially reported primary role SYSADMIN and warehouse COMPUTE_WH. Before any project-table count, the session selected the Phase 2 handover's SYSADMIN_CHILD and existing COMPUTE_WH_XS, with secondary roles disabled. No account objects or grants were changed.

| Evidence | Operation and result | Assessment |
|---|---|---|
| E01 | Context query returned SYSADMIN_CHILD, secondary roles `{"roles":"","value":""}`, COMPUTE_WH_XS | Session role/warehouse verified, not proof of least privilege |
| E02 | `SHOW WAREHOUSES LIKE 'COMPUTE_WH_XS'`: size X-Small, initially suspended, auto-resume true, auto-suspend 60 | Existing X-Small verified; not created, resized or explicitly resumed |
| E03 | One read-only UNION ALL of COUNT(*) over the five fully qualified Bronze tables, LIMIT 5; each result also returned CURRENT_ROLE/CURRENT_WAREHOUSE | Live counts below; not catalog estimates |
| E04 | `SHOW GRANTS TO ROLE SYSADMIN_CHILD`, followed by a bounded account/role-grant projection | CREATE DATABASE and BIND SERVICE ENDPOINT account privileges; role grants include NETWORKADMIN, FUNC_ACCOUNT_ADMIN and SYSADMIN_ROLE_PARENT |
| E05 | Discovery scout: DESCRIBE/catalog inspections of Bronze; no recommended primary identifier returned | Object names below are grounded in repository DDL and E03, not a guessed discovery result |

**Step 1 is PARTIAL, not a compliant non-admin PASS.** E04 establishes broad role inheritance requiring access-owner review; SYSADMIN_CHILD must not be certified non-admin merely because it is not named SYSADMIN. Further Snowflake reads stopped after E04. No alternative role/connection/credential was tried, no grants requested or changed, and no permission-denial workaround was attempted. There was no authentication or insufficient-privilege error in the operations performed. D1 must supply a genuinely approved non-admin role before further live profiling or implementation. Counts remain valid observations under the explicitly recorded role, not evidence that the access requirement was satisfied.

The project `.env` exists and sets DEMO_MODE=true; it contains no SNOWFLAKE_ROLE or SNOWFLAKE_WAREHOUSE assignment. Thus the Phase 2 handover, not current app configuration, supplied those settings. Do not write credentials or change `.env` in this session. No further Snowflake statement was issued after the role-grant assessment; session settings were last SYSADMIN_CHILD / secondary roles NONE / COMPUTE_WH_XS.

Snowflake documentation consulted for session context, warehouse inspection, role inheritance and aggregate edge cases: [USE](https://docs.snowflake.com/en/sql-reference/sql/use), [CURRENT_SECONDARY_ROLES](https://docs.snowflake.com/en/sql-reference/functions/current_secondary_roles), [SHOW WAREHOUSES](https://docs.snowflake.com/en/sql-reference/sql/show-warehouses), [inherited access considerations](https://docs.snowflake.com/en/user-guide/inherited-grants-intro), [COUNT_IF](https://docs.snowflake.com/en/sql-reference/functions/count_if).

### Source inventory and profiling status
All business columns are STRING, plus _SOURCE_FILE and _LOADED_AT (`snowflake/02_bronze.sql:13-40`). Row counts are E03 live results. Grains are documented contracts, not newly proven uniqueness. Key-null rates are historical Phase 2 evidence, NOT current profiling. Five-row samples and current key-null/duplicate profiles were not collected before the access-policy stop; they remain explicitly unverified.

| Object or file | Purpose | Scout findings / evidence |
|---|---|---|
| METADATA_MIRROR.BRONZE.RAW_CUSTOMERS | Customer source | 1,000 live rows; customer_id grain/key; 13 columns; historical key-null rate 0%; current rate/sample unverified |
| METADATA_MIRROR.BRONZE.RAW_LOANS | Loan source | 2,000 live rows; loan_id key, customer_id FK; 10 columns; historical key-null rate 0%; current rate/sample unverified |
| METADATA_MIRROR.BRONZE.RAW_PAYMENTS | Collections source, insufficient revenue evidence | 10,000 live rows; payment_id key, loan_id FK; 9 columns; historical key-null rate 0%; current rate/sample unverified; no outcome or component fields |
| METADATA_MIRROR.BRONZE.RAW_EXPENSES | Expense source | 500 live rows; expense_id key; 8 columns; historical key-null rate 0%; current rate/sample unverified |
| METADATA_MIRROR.BRONZE.RAW_BUDGETS | Budget source | 120 live rows; budget_id key, intended department/month grain; 6 columns; historical key-null rate 0%; current rate/sample unverified |
| METADATA_MIRROR.SILVER / METADATA_MIRROR.GOLD targets | Future transformations | Phase 2 says empty; scout found no matching views in catalog. Current absence is NOT proven by an empty search; counts/null rates/samples unverified |
| METADATA_MIRROR.AUDIT.QUALITY_CHECK_RESULTS / METADATA_MIRROR.AUDIT.TRUST_SCORES | Proposed quality/score deployment targets | Defined in code; scout did not find them in catalog. Do not claim deployed or absent without authorized inspection |
| README.md:95-101; multiagent/AGENTS.md:14-65; rubric.md:6-20 | Ownership, boundaries and gates | Dev 1 owns 03/04 and finance service; Dev 2 owns 05-08 and trust service; independent review required |
| docs/phase2_handover.md:43-68 | Historical controls | Counts match E03; historical zero null keys/duplicate IDs/orphans/cast failures, not revalidated now |
| snowflake/03_silver.sql:8-73 | Silver implementation | Five views; TRY casts, normalization, deduplication by trimmed key and load timestamp |
| snowflake/04_gold.sql:7-57; services/finance_service.py:19-72 | Gold/service contracts | Seven views; loan/payment facts, collections, portfolio, budget actuals, four headline KPIs; no revenue |
| snowflake/06_quality_checks.sql:41-101 | Quality inventory | 22 emitted checks: 5 completeness, 7 validity, 5 uniqueness and 5 freshness; no reconciliation |
| snowflake/07_trust_score.sql:12-33; services/trust_service.py:10-39 | Score contracts | Four dimensions, missing dimensions scored as zero, no bands or evaluation/critical state |
| tests/test_data_quality.py:13-62; tests/test_financial_metrics.py:8-23; tests/test_agents.py:25-35 | Baseline coverage | Generator, old trust arithmetic, formatting, routing/demo tests; no retained Silver/Gold integration or AppTest coverage |

Historical financial controls from `docs/phase2_handover.md:63` are principal INR 6,271,809,840.00; paid INR 1,214,338,277.63; expenses INR 124,166,316.31; budgets INR 179,538,294.64. They are not newly verified totals and are NOT revenue. Current load timestamps/freshness were not queried. A 2026-12-21 load would fail the existing 24-hour rule if unchanged, but no current freshness result is asserted.

### Local verification
- Existing interpreter: Python 3.12.10; installed snowflake-snowpark-python 1.60.0. The Phase 1 package blocker is superseded by this current evidence; no package was installed or changed here.
- Existing suite: `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`, with DEMO_MODE=true: **33 passed in 1.03s**. No new tests were written, no CSV files regenerated and no live app connection/AppTest run was performed.
- The passing baseline proves existing tests only, not Window 3 requirements. New test identifiers below are proposed, not executed.

### Step 2: requirement gaps
| ID | Requirement / current evidence | Gap and impact | Owner |
|---|---|---|---|
| G1 | Silver normalization and casts, `03_silver.sql:10-23,27-51` | Empty strings stay empty; failed casts become NULL without reasons; no explicit invalid-row disposition; _SOURCE_FILE is dropped | Dev 1 |
| G2 | Dedup by trimmed key, ordered only by _loaded_at, `03_silver.sql:23,37,51,63,73` | Tied conflicting versions have no deterministic policy; null/blank keys can collapse; discarded occurrences lack provenance | Dev 1, Dev 2 evidence contract |
| G3 | Budgets intended department/month grain, `03_silver.sql:65-73` | Dedup uses budget_id, so different IDs at the business grain survive; generator can also repeat loan/due-date combinations (`generate_data.py:82-98`) | Dev 1; human grain decision |
| G4 | Revenue absent, `04_gold.sql:18-23,50-57`; `02_bronze.sql:26-30` | No authoritative success, interest, principal or collected fee classification; amount_paid cannot be relabeled revenue or assumed all principal | Dev 1; source owner |
| G5 | Gold aggregation/join contracts, `04_gold.sql:12-57` | No cross-layer controls; left joins retain orphans without eligibility flags; collections use due month; budget actuals combine unequal source horizons | Dev 1, Dev 2 reconciliation |
| G6 | Quality counts only, `06_quality_checks.sql:10-19,41-80` | No failed keys/reasons or source occurrences; incomplete required-field/cast/domain/FK coverage, including loan-to-customer existence | Dev 2; Dev 1 flags |
| G7 | Raw-key duplicate checks, `06_quality_checks.sql:81-96` | Checks and Silver use different canonical keys; null keys counted alongside duplicates; reported SILVER label obscures BRONZE source | Dev 2 |
| G8 | Four weights, `07_trust_score.sql:17-31`; `trust_service.py:10-24` | Need five exact weights and a duplicate-free pass measure, not a positively rewarded duplicate rate; define check versus record aggregation | Dev 2 |
| G9 | Missing rates coalesced to zero; grouped observed tables only, `07_trust_score.sql:12-33` | Cannot detect one missing required check inside an otherwise present dimension, absent expected tables, incomplete runs or empty sources | Dev 2 |
| G10 | No band/evaluation/critical fields, `07_trust_score.sql:25-33`; `trust_service.py:29-39` | Need exact boundaries, nullable numeric score, missing-check reasons and critical issues independently of any score/band | Dev 2 |
| G11 | Freshness and run selection, `06_quality_checks.sql:22-27,36,97-109`; `trust_service.py:27-69` | Fixed 24h policy unapproved for static snapshot; MAX(run_id) and separate reads provide no shared run/as-of contract or coverage manifest | Dev 2 |
| G12 | Failure vs demo fallback, `snowflake_connection.py:78-92`; `finance_service.py:25-28`; `trust_service.py:34-39` | A connected-query error can return synthetic values; empty KPI results also fall back. Explicit demo, unavailable live data and evaluated zero must differ | Dev 1/2 service contracts; Dev 3 connection dependency |
| G13 | Page averages numeric scores, displays only FAIL, `pages/3_Data_Trust.py:11-37` | Missing checks may read as no failures; no bands/Not evaluated/critical banner or failed-record drill-down; service changes alone cannot complete user-visible behavior | Dev 3 dependency, not authorized now |
| G14 | Existing tests and definitions, `test_financial_metrics.py:16-23`, `architecture.md:52`, `05_metadata.sql:118`, `agents/prompts.py:16-19` | Old formula and missing-as-zero expectation; no revenue/reconciliation/negative fixture coverage; docs/prompt must eventually agree | Dev 1/2; Dev 3 prompt dependency |

The generator's principal/tenure installment formula (`data/generate_data.py:85-98`) does not establish a trusted revenue allocation. Likewise, negative days_late can mean early payment; it is not automatically invalid. No deliberately corrupted Bronze records were reported in Phase 1, but that does not prove all current/new checks pass. Failed-record behavior can be tested with isolated in-memory fixtures; a Bronze reload is neither necessary nor authorized.

## Deliverables
Only items 1 and 2 are produced now. Remaining rows describe proposed future work and do not authorize edits or execution.

| # | Deliverable | Location |
|---|---|---|
| 1 | Gate 1 implementation brief with evidence, decisions and ownership | multiagent/work/w3-silver-gold-trust/brief.md |
| 2 | Append-only status and explicit stop state | multiagent/work/w3-silver-gold-trust/status.md |
| 3 | Dev 1: Silver validation/disposition and Gold metric/reconciliation contracts | snowflake/03_silver.sql, 04_gold.sql; services/finance_service.py; tests/test_data_quality.py |
| 4 | Dev 2: required-check inventory, coherent run evidence, record/aggregate failures, reconciliation and trust calculation | snowflake/06_quality_checks.sql, 07_trust_score.sql; services/trust_service.py; tests/test_financial_metrics.py |
| 5 | Dev 2: limited field/lineage/privacy and trust-definition documentation sync | snowflake/05_metadata.sql; docs/architecture.md; docs/data_dictionary.md |
| 6 | Dependency specification only: render bands, Not evaluated, critical failures and honest source status; align existing trust prompt | Dev 3 owns pages/3_Data_Trust.py, services/snowflake_connection.py, agents/prompts.py and consumers; no changes now |
| 7 | Future Builder handover, independent Reviewer scorecard | multiagent/work/w3-silver-gold-trust/handover.md and scorecard.md, not created by Orchestrator |

### Proposed implementation contracts, subject to D2-D8
- **Silver disposition:** preserve business key, source object/file/load provenance, validation rule IDs and reasons for each failed source occurrence; distinguish accepted, superseded and invalid dispositions. Null keys/identical duplicates need an auditable occurrence/count contract without inventing a source row number.
- **Reconciliation:** named metric, source/target FQNs, common period/cutoff, expected/actual values, delta, approved tolerance, status, criticality and reason. Explain transformations and exclusions; raw totals need not equal cleaned totals without a disposition bridge. Independent checks must not merely restate the same faulty Gold calculation.
- **Quality evidence:** one result per run/object/check; expected-check manifest and rule version; dimension, evaluated population, failed count, status and reason. A row-level failure report links run/check/source occurrence and minimal non-PII identifiers. Aggregate freshness/reconciliation failures use metric/period evidence, not invented failed customer records. Multiple rule failures on one row do not equal multiple distinct bad records.
- **Trust:** dimension rates in [0,1]; `100 * (0.25 freshness + 0.25 completeness + 0.20 validity + 0.20 reconciliation + 0.10 duplicates)`. Duplicates means the approved duplicate-free pass measure. Exactly five weights, summing to 1; no silent reweighting when evidence is missing.
- **Evaluation:** compare expected checks with observed results for the same object/run. Any missing required check, including within a populated dimension, yields Not evaluated, NULL score/band and named reasons. Preserve expected objects with no results. Required input unavailable or failed execution cannot become PASS or synthetic live evidence; finalize zero-row handling in D5.
- **Bands:** Green 95-100 inclusive; Amber 80 inclusive to below 95; Red below 80. Propose classifying the unrounded score and rounding only display values; D5 confirms this policy.
- **Critical visibility:** carry critical_failure_count and critical issue identities/evidence alongside numeric score, band or Not evaluated. Do not dilute, filter or truncate away critical failures. Critical FAIL with otherwise high rates remains visible, including when another required check is missing. Any additional band override needs human approval; none is assumed.
- **Run coherence:** consumers receive the same run ID, rule version, evaluation coverage and as-of time across scores, failures and freshness; no mixing old checks into a newer incomplete run. Historical failures remain retrievable; clearing current critical state requires evaluated evidence, not omission.

## Acceptance criteria
Each criterion has a proposed pytest or AppTest check. These checks do not exist yet unless explicitly identified as baseline. Live SQL validation is deferred until D1 and an explicit execution target/permission are resolved; no shared fixtures or deployment is allowed by this brief alone.

| ID | Acceptance criterion | Proposed executable check / evidence |
|---|---|---|
| AC1 | Approved non-admin role, secondary roles disabled and existing X-Small verified before reads; bounded five-row non-PII source samples and current key/null/duplicate profiles recorded | `test_access_preflight_rejects_unapproved_role_or_warehouse`; repeat recorded E01-E03 plus approved profiles. Currently BLOCKED by D1 |
| AC2 | Silver canonicalizes approved fields, detects every required cast/domain/key/FK failure and preserves disposition/provenance without silently dropping evidence | `test_silver_cast_failures_have_rule_and_source_evidence`; `test_silver_null_blank_keys_and_orphans_are_reported`; parameterize every typed field |
| AC3 | Duplicate checks use Silver's canonical keys; equal-load conflicts and department/month budgets follow the approved deterministic policy | `test_duplicates_use_canonical_keys`; `test_equal_load_conflicts_follow_approved_disposition`; `test_budget_business_grain_is_enforced` |
| AC4 | Revenue includes only explicitly successful paid interest and paid late fees; principal and unsuccessful components contribute nothing. Unknown classification is unavailable, not zero. No numeric live claim without source contract | `test_revenue_successful_interest_and_fees_only`; `test_principal_does_not_change_revenue`; `test_unknown_payment_components_leave_revenue_not_evaluated`. Numeric integration BLOCKED by D2 |
| AC5 | Counts/amounts reconcile Bronze dispositions to Silver and Silver to Gold at agreed keys/periods, including component revenue, loan principal, collections, expense and budget controls; no offsetting mismatch hidden by a grand total | `test_reconciliation_accounts_for_exclusions_and_duplicates`; `test_reconciliation_detects_offsetting_group_errors`; Reviewer independently recomputes from Silver under approved future access |
| AC6 | Every new rule has a quality check; row-level failed counts match detail grain; duplicate and aggregate-check failures retain their correct grain and reconcile to the summary | `test_each_validation_rule_has_quality_check`; `test_failed_record_counts_match_check_grain`; `test_aggregate_failures_have_metric_evidence_not_fake_records` |
| AC7 | SQL and Python implement exact 25/25/20/20/10 weights, duplicate-free direction and approved dimension aggregation, with no out-of-range/nonfinite rates | `test_trust_weights_match_five_dimension_contract`; `test_sql_python_trust_parity`; `test_invalid_rates_cannot_produce_valid_band` |
| AC8 | 0, 79.9, 80, 94.9, 95 and 100 map to Red, Red, Amber, Amber, Green and Green; just-below-boundary scores obey approved rounding policy | `test_trust_band_boundaries`; `test_band_classification_uses_approved_precision` |
| AC9 | Missing dimension, one missing required check within an existing dimension, absent expected table, empty history, failed run and required unavailable input produce Not evaluated with named reasons, NULL score/band | `test_missing_required_check_within_dimension_not_evaluated`; `test_absent_object_and_empty_history_not_evaluated`; `test_missing_inputs_never_imply_pass`; zero-row case under D5 |
| AC10 | Critical reconciliation failures survive a high/Green score, Not evaluated state, table/overall roll-ups and result-size limits; omission cannot clear them | `test_critical_failure_visible_with_green_score`; `test_critical_failure_visible_with_missing_check`; `test_critical_failure_not_lost_in_rollup_or_truncation` |
| AC11 | Results use one run/cutoff/rule version; duplicate check rows cannot bias rates; freshness boundary, missing timestamp and static snapshot semantics are explicit | `test_trust_outputs_share_run_and_as_of`; `test_duplicate_check_results_rejected`; `test_freshness_boundary_and_missing_load_time` |
| AC12 | Reporting periods and join cardinality are explicit; empty/zero-denominator results and missing budget/actual groups do not fabricate values | `test_gold_joins_do_not_multiply_facts`; `test_month_crossing_obeys_metric_contract`; `test_budget_actual_period_alignment`; `test_empty_financial_inputs_are_explicit` |
| AC13 | Live errors/unavailable data differ from labeled demo output; demo/live result schemas align; user-controlled filters are bound and queries bounded | `test_query_error_never_becomes_live_demo_score`; `test_trust_demo_schema_matches_live_contract`; `test_failed_record_filters_are_bound_and_bounded` |
| AC14 | All required definitions and new sensitive fields are documented, with SQL/Python/service contracts synchronized and no PII copied into failure reasons or AI context | `test_window3_metadata_and_score_contracts_match`; `test_failed_record_payload_excludes_pii`; existing prompt requires separate Dev 3 approval |
| AC15 | Existing and new offline tests pass; zero/no-failure/empty, null, duplicate, orphan and intentionally failing fixtures included without altering shared data | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider` with DEMO_MODE=true; current baseline 33 passed, not evidence of new ACs |
| AC16 | No prohibited edits or shared writes; future approved SQL reruns safely and handover describes non-destructive rollback | `test_sql_has_no_destructive_table_operations`; version-control diff and unchanged Bronze controls. Rerun/integration checks only in an explicitly authorized future target; unavailable now |
| AC17 | User-visible states show Not evaluated and critical reconciliation warnings without numeric/empty-success misrepresentation | Proposed AppTest: `test_data_trust_not_evaluated_and_critical_warning`; `test_data_trust_empty_history_not_claimed_healthy`; BLOCKED until separately authorized Dev 3 changes. Backend-only approval cannot close this criterion |

No blanket "all quality checks PASS" or "all trust scores 100" acceptance target is imposed. Stale, missing or genuinely failing evidence must remain honest. Historical controls are baselines to compare after authorized reprofiling, not forced answers. Every criterion must have evidence in the future handover; skipped integration/UI work stays blocked, not passed.

## Constraints
- Standards: `multiagent/AGENTS.md` 1-9; template headings/order preserved. Only the human can approve Gate 1 or change the rubric.
- No code, SQL script, test, application, shared document or Snowflake-object modification during this session. Only brief.md and status.md are writable project deliverables.
- Gate 1 approval of a design is not permission to override the current no-shared-write/no-source-edit rules. Future Builder scope must explicitly name allowed files and execution target; deployment remains separately blocked unless authorized.
- Use an approved non-admin role and existing X-Small only. Role naming or the Phase 2 handover cannot substitute for current approval/effective-access verification. Stop on refusal; no connection/credential/role workaround.
- Bronze stays unchanged; no staging/reload/regeneration to fabricate failure examples. Test negative cases offline; shared bad-data injection is unnecessary.
- Keep service queries bound/bounded, new PII out of evidence payloads and Cortex prompts, and all synthetic results labeled. Developer/Analyst/CFO selection is not access control.
- Preserve ownership. Dev 2 does not silently implement Dev 1's Silver/Gold changes or Dev 3's application changes.
- Do not invent success rules, interest allocation, fee formulas, refund handling, reporting cutoffs or tolerance. No new financial metrics such as profit are implied by this request.
- Sequential phases and numbered SQL order if execution is later authorized: 03 -> 04 -> necessary 05 sync -> 06 -> 07. No 08, B7/B8/B9 or Window 4 execution.
- Reviewer in a new chat: Gate 2 requires >=8/10, no BLOCKER, independent Silver reconciliation and AC evidence; at most three build/review loops. No self-scoring or automatic release.

## Task plan
Preparation is complete only when the brief/status are saved; implementation tasks below remain NOT STARTED. A human decision is the next action, not a Builder invocation.

| Task | Role | Depends on | Status |
|---|---|---|---|
| T0 | Orchestrator: evidence, gaps, proposed contracts and status | Required inputs | Prepared; awaiting Gate 1 |
| T1 | Human/access owner: resolve D1 and bounded future authorization | This brief | DONE 2026-12-24: SYSADMIN_CHILD accepted with recorded risk |
| T2 | Human financial owner with Dev 1/Dev 2: settle D2-D8 and approve Gate 1 | T1; source contracts | Decisions DONE 2026-12-24; Gate 1 approval PENDING |
| T2a | Builder, Dev 1: extend generator (status, EMI components, late fee), regenerate, update 02 Bronze DDL, reload RAW_PAYMENTS once | Gate 1; D2a-D2c | NOT STARTED |
| T3 | Builder, Dev 1: Silver validation/disposition and tests (03) | T2a; D3 | NOT STARTED |
| T4 | Builder, Dev 1: Gold contract/reconciliation and finance service (04) | T3 accepted; D2/D3/D4 | NOT STARTED |
| T5 | Builder, Dev 2: limited 05 metadata contract sync | T4 finalized columns and definitions | NOT STARTED |
| T6 | Builder, Dev 2: quality inventory, failed-record and reconciliation evidence (06) | T5; D4/D5/D6 | NOT STARTED |
| T7 | Builder, Dev 2: trust score, states, service/tests (07) | T6; D5/D6/D7 | NOT STARTED |
| T8 | Builder, Dev 3: Data Trust page and trust prompt, sequentially after backend | T7; D8 | NOT STARTED |
| T9 | Builder handover, then independent Reviewer in new chat | All approved ACs evidenced; T8 or explicit partial-delivery scope | NOT STARTED |

### Step 3: ownership and handoffs
| Responsibility | Dev 1 | Dev 2 |
|---|---|---|
| Owned Window 3 files | 03_silver.sql, 04_gold.sql, finance_service.py, test_data_quality.py | Necessary 05 sync, 06_quality_checks.sql, 07_trust_score.sql, trust_service.py, test_financial_metrics.py |
| Source/Silver | Obtain authoritative source contract; normalization, deterministic disposition, stable grains, validation provenance | Specify required controls and minimum failure evidence; consume Dev 1 outputs |
| Gold/finance | Own metric semantics implementation and aggregation/column contracts | Independently specify/check reconciliations, tolerance/criticality approved by human |
| Quality/trust | Supply versioned keys, source cutoff, expected population and excluded/superseded totals | Own check inventory, run coverage, failure report, exact weights/bands/Not evaluated and critical visibility |
| Handoff | Before T5: column names/types, grain, eligibility, provenance, control totals, source availability and unresolved decisions | Before T8: one run/as-of contract, nullability, labels, critical details, failed-record filters and expected presentation states |

Dev 3 owns pages, connection helper, agents and prompts (README.md:101). Those are dependencies only; do not assign them to Dev 2 or silently start a new window. General ownership of 08/cost service does not place cost work in Window 3.

### Missing fields and blockers
| ID | Missing evidence / blocker | Consequence and safe next step |
|---|---|---|
| BL1 | Approved non-admin role not established; E04 broad inherited roles | Live profiling/compilation/deployment halted. Human supplies approved least-privilege role; do not self-switch to hunt for access |
| BL2 | Authoritative payment outcome and success mapping | Dates, positive amounts, loan status or full payment cannot establish success; source-owner contract needed |
| BL3 | Paid interest/principal/fee amounts OR typed component amount, with stable payment/component identity | Cannot isolate revenue or prove principal exclusion from current Bronze; do not derive interest from annual loan rate or fees from days_late |
| BL4 | Recognition/settlement date, period, partial/refund/reversal/waiver treatment and independent controls not agreed | Revenue period/tie-outs cannot be certified; request explicit business decisions only where applicable |
| BL5 | No authorization to change source/application/shared objects | This session can deliver only planning artifacts; future work requires explicit boundaries, not inferred permissions |
| BL6 | Required-check manifest, rate aggregation, critical list/tolerance and source-freshness contract undecided | Scoring semantics cannot be completed by changing constants alone |
| BL7 | UI/connection/prompt contracts cannot represent all required states without Dev 3 changes | Full user-visible completion remains blocked; backend-only delivery must be identified as partial |

Absence of deliberate corrupted Bronze rows is a test-coverage concern, not a hard blocker: use isolated fixtures. Python/Snowpark installation is no longer an observed blocker; the live app connection remains unverified.

### Decisions requiring human approval
| ID | Decision and owner | Proposed safe stance / unresolved detail |
|---|---|---|
| D1 | Access owner + human: approved role and future execution permission | Supply a genuinely non-admin project role; retain existing verified X-Small. No further live work under the broad handover role. Name permitted future files/target separately; no grants or shared writes now |
| D2 | Financial/source owner: authoritative revenue source | Provide explicit success mapping and paid component data (interest, late fees, principal), identifiers and relevant reversal semantics. Recommended while unavailable: revenue Not evaluated, never collections-as-revenue or invented zero. Source enrichment is a separately approved prerequisite, not an automatic Bronze reload |
| D3 | Financial/data owner: grains, eligibility and reporting periods | Confirm payment versus installment grain, budget revisions/business key, due-month versus receipt-month labels, budget/expense horizon and invalid/orphan/duplicate treatment; early payment not automatically invalid |
| D4 | Financial owner + Dev 2: reconciliation matrix | Approve per-metric/group control sources, tolerances, precision, cutoffs and critical list. No numeric tolerance assumed. Counts and monetary controls need separate units; global agreement must not hide offsetting errors |
| D5 | Dev 2 + human: scoring coverage and measurement | Propose per-object score (existing contract), expected-check inventory with all five required dimensions; agree dimension check-pass versus record-pass aggregation, zero-row policy and run completion. Propose unrounded band classification. Any portfolio roll-up must retain Not evaluated coverage and critical flags |
| D6 | Dev 2 + human: freshness and critical presentation | Keep actual load age honest; confirm 24-hour SLA versus approved static-snapshot policy. Critical issues always separate and visible; approve any additional band override, expiry or unresolved-failure carry-forward semantics |
| D7 | Human/data owner: failure evidence interface | Approve minimal non-PII record provenance, duplicate occurrence counting, aggregate failure detail, retention and access. Decide future AUDIT table/view design only within an explicitly permitted target |
| D8 | Human: approval scope and cross-owner boundary | Approve/revise/hold this brief. Keep Dev 1 -> Dev 2 sequential. Confirm whether future approval covers backend planning only or a separately authorized Dev 3 dependency; full Window 3 cannot be called complete with AC17 blocked. No Window 4, commit, push or release permission implied |

### Human decisions recorded (2026-12-24, Ranjeet, taking over from Aviral)
These supersede the "proposed safe stance" column above where they conflict. Gate 1 is still PENDING until the human approves the revised brief explicitly.

| ID | Decision | Consequence for the brief |
|---|---|---|
| D1 | Accept `SYSADMIN_CHILD` for W3 with secondary roles NONE and existing X-Small `COMPUTE_WH_XS`. Accepted risk: the role inherits NETWORKADMIN and other broad roles. Follow-up (not done in this session): create database roles `METADATA_MIRROR.MM_DEVELOPER` and `MM_READER` and switch once a Snowflake admin grants them to an account role | BL1 resolved by human risk acceptance, not by least-privilege proof. Read-only reprofiling (AC1) may resume under this role |
| D2 | The synthetic generator (`data/generate_data.py`) is the authoritative revenue source. Extend payments with `payment_status` and paid `interest_paid`, `principal_paid`, `late_fee_paid` components; then reload Bronze `RAW_PAYMENTS` | BL2 and BL3 resolved by a source-contract change. Bronze reload is approved in principle as a Dev 1 prerequisite task (T2a), executed only by the Builder after Gate 1. Remaining D2 detail (status values, allocation order, reversal treatment) to confirm below |
| D8 | Backend first (Dev 1 Silver/Gold, then Dev 2 quality/reconciliation/trust), then Dev 3 Data Trust page changes, sequentially | AC17 is in scope as the final sequential step (T8), not blocked. Window 4, commits, pushes and release still need separate permission |
| D2a | Interest: reducing-balance EMI. `emi = P*r*(1+r)^n / ((1+r)^n - 1)`, `r = interest_rate/12/100`; each instalment's interest = outstanding balance * r, principal = emi - interest. `amount_due` becomes the EMI (not principal/tenure) | Generator and `test_data_quality.py` amount checks change; Phase 2 principal control total is unaffected |
| D2b | Late fee: fixed INR 500 when `payment_date > due_date` | `late_fee_paid` = 500 only on successful late payments |
| D2c | Status mix SUCCESS 90% / FAILED 7% / REVERSED 3%. Only SUCCESS counts. Allocation waterfall on a successful payment: late fee, then interest, then principal; partial payments fill in that order. FAILED and REVERSED rows carry 0 in all paid components | Revenue = SUM(interest_paid + late_fee_paid) WHERE payment_status = 'SUCCESS'. Principal never counts. AC4 checkable |
| D2d | (2026-12-24, Option A) `amount_paid` holds the attempted amount for every status, including FAILED and REVERSED; paid components stay 0 for those rows | Collections = SUM(amount_paid) WHERE payment_status = 'SUCCESS' (equivalently the sum of paid components). Gold (T4) must never sum amount_paid across all statuses. No regeneration or second reload |
| D3 | Payment-attempt grain (`payment_id`). Revenue and collections by receipt month (`payment_date`); amount due by due month. Budgets unique per department + month. Invalid, orphan and duplicate rows are kept in Silver with `is_valid` flag and `invalid_reason`; Gold uses valid rows only. Early payment is not invalid | G1, G2, G3, G5 contracts fixed; AC2, AC3, AC12 checkable |
| D4 | Controls: Bronze -> Silver row counts reconcile exactly per table (Silver keeps every row, flagged). Silver -> Gold monetary totals reconcile per month within INR 1.00 (rounding tolerance). Critical: principal, collections and revenue mismatches | G5 closed; AC5 and AC10 checkable. Counts and money use separate controls; per-month grouping prevents offsetting errors |
| D5 | Per-table score. Dimension rate = passed required checks / required checks for that dimension (check-pass). A table with 0 rows is Not evaluated. Band from the unrounded score; display rounded to 1 decimal | G8, G9, G10 closed; AC7, AC8, AC9 checkable |
| D6 | Freshness passes when the latest Bronze `_LOADED_AT` for the table is at or after the approved snapshot as-of timestamp stored in `AI.AI_CONFIG` (`snapshot_as_of`). The real load age is still shown. Critical issues are always shown separately; no band override approved | G11 closed; AC11 checkable |
| D7 | New table `AUDIT.QUALITY_FAILED_RECORDS`: run_id, check_name, table_name, business key, source file, reason, occurrence count. No PII columns (name, email, phone, PAN, date of birth). 90-day retention. Negative cases come from isolated in-memory test fixtures; Bronze is not corrupted | G6, G7 closed; AC6 and AC14 checkable |

### Human decisions recorded after scorecard loop 1 (2026-12-24 12:00, Ranjeet)
| ID | Decision | Consequence for the brief |
|---|---|---|
| D9 (F4) | The TRUNCATE already run on `BRONZE.RAW_PAYMENTS` in T2a is accepted in writing as a one-off. Any future reload must use DELETE + COPY in one transaction; TRUNCATE stays forbidden | F4 closed by human acceptance. Builder documents the compliant pattern and the Time Travel recovery in the handover rollback section. No second reload |
| D10 (F5) | Builder commits loop 2 work locally on `feature/w3-silver-gold-trust`. No push, PR or merge | Reviewer scores `git diff main...feature/w3-silver-gold-trust` |
| D11 (F6) | Deploying `snowflake/05_metadata.sql` (GOVERNANCE and AI writes) to METADATA_MIRROR is authorized. `snapshot_as_of = 2026-12-21 05:30:00 -0800` is confirmed | Added to the approved Snowflake writes. Builder then re-runs 06 and shows one EVALUATED TRUST_SCORES run (score, band, critical count) |
| D12 (F7, F8) | F7: document the INR 0.02 EMI precision tolerance (data dictionary or tests). F8: removing the stale `payments.csv.gz` from RAW_STAGE is authorized (this file only) | One extra approved Snowflake write: `REMOVE` of that one stage file. No other stage or Bronze change |

**Fixed requirements (unchanged):** revenue = successful interest + successful late fees, principal excluded; weights Freshness 25%, Completeness 25%, Validity 20%, Reconciliation 20%, Duplicates 10%; Green 95 to 100, Amber 80 to below 95, Red below 80; any missing required check = Not evaluated; critical reconciliation failures always visible.

**Blocker status after decisions:** BL1 resolved by risk acceptance (D1). BL2, BL3 resolved by D2. BL4 resolved by D2c, D3, D4. BL5 resolved once Gate 1 is approved with the file list below. BL6 resolved by D4 to D7. BL7 resolved by D8 (sequential T8).

**Files the Builder may change after Gate 1** (and nothing else): `data/generate_data.py`, `snowflake/02_bronze.sql` (new payment columns), `03_silver.sql`, `04_gold.sql`, `05_metadata.sql`, `06_quality_checks.sql`, `07_trust_score.sql`, `services/finance_service.py`, `services/trust_service.py`, `tests/`, `docs/data_dictionary.md`, `docs/architecture.md`; then for T8 only `pages/3_Data_Trust.py` and `agents/prompts.py`. Execution target: `METADATA_MIRROR` under `SYSADMIN_CHILD` / `COMPUTE_WH_XS`. Approved Snowflake writes: reload `BRONZE.RAW_PAYMENTS` once for the new columns (T2a), create Silver/Gold views, AUDIT tables/views/procedure. Still not approved: grants, warehouses, tasks or schedules, Window 4, release.

**Gate 1 stop:** no Builder has been invoked, no scorecard issued and no gate approved. The human must approve the brief and record unresolved/conditional decisions explicitly. If later authorized, the next implementation role is Dev 1 Builder, not Dev 2 Builder; the routing prompt is:

`$finova-builder read multiagent/work/w3-silver-gold-trust/brief.md and status.md; verify human Gate 1 approval and explicit file/target authorization; implement only the approved Dev 1 Silver scope first, loop 1; stop on unresolved dependencies; do not reload Bronze, modify unauthorized shared objects, start Window 4, commit or push.`

This prompt is a future routing reference only. Do not run it while Gate 1 is PENDING.