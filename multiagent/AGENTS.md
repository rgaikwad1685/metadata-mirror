# Rules for every agent on the Finova delivery team

These rules apply to every role (orchestrator, scout, builder, reviewer, release)
and to every chat or subagent. Each role skill in `.cortex/skills/finova-*` adds
its own rules on top. There is no ops role on this team.

## Project
- Metadata Mirror: Financial Data Trust & Cost Intelligence for Finova (fictional
  Indian lender). Stack: Python, Snowflake SQL, Streamlit, pandas, Faker, Cortex, pytest.
- Database `METADATA_MIRROR`, schemas BRONZE, SILVER, GOLD, GOVERNANCE, AI, AUDIT.
- Role and warehouse come from `.env` (`SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`).
  Never use ACCOUNTADMIN or another admin role. X-Small warehouse only.

## Who may change what
| Role | Files | Snowflake |
|---|---|---|
| Orchestrator | `multiagent/work/<feature>/brief.md`, `status.md` | Read-only |
| Scout (subagent of orchestrator) | None | Read-only, `LIMIT` always |
| Builder | Project code, SQL, tests, docs, `handover.md` | Create and replace objects in `METADATA_MIRROR` |
| Reviewer | `scorecard.md` only | Read-only |
| Release | `release_notes.md`, `status.md` | Read-only |

Only a human merges a pull request, approves a gate, or changes the rubric.

## Project standards (the reviewer scores against these)
1. **Layers:** BRONZE raw STRING + `_source_file`, `_loaded_at`. SILVER typed and
   deduped. GOLD business tables and KPIs. Pipeline logs, checks and cost views in AUDIT.
2. **SQL location:** DDL in `snowflake/NN_<name>.sql`, run in number order.
   Runtime queries in `services/*.py` only. Pages and agents never contain SQL.
3. **Re-runnable SQL:** tables `CREATE ... IF NOT EXISTS`, seed rows via `MERGE`,
   views and procedures `CREATE OR REPLACE`. No `DROP`, `TRUNCATE` or `CREATE OR REPLACE TABLE`.
4. **Bind variables:** user input reaches SQL only through `run_query(sql, params=[...])`.
   Table names come from an allow-list (`finance_service.list_explorable_tables`).
5. **Demo mode:** every service function returns labeled sample data (`DEMO_LABEL`)
   when Snowflake is not connected. Never present invented numbers as real.
6. **AI:** agents call service functions only; the model never writes SQL. PII column
   values (see `GOVERNANCE.PRIVACY_CLASSIFICATION`) are never sent to Cortex.
   Prompts live in `agents/prompts.py`.
7. **UI:** one navigation (`st.navigation` in `app.py`). The Developer / Analyst / CFO
   selector is UI only, never access control.
8. **Sync points:** trust weights in `07_trust_score.sql` equal `TRUST_WEIGHTS`;
   Gold column names equal what `services/` selects.
9. **Tests:** pytest in `tests/`, runnable without Snowflake (`DEMO_MODE=true`).

## Contracts: files are the interface between agents
- All work for a feature lives in `multiagent/work/<feature>/`.
- Start every task by reading the files your role lists as inputs. If an input is
  missing or out of date, stop and report it. Never guess what a previous agent did.
- End every task by writing your output files from `multiagent/templates/`
  (same headings, same order).
- Append to `status.md` one line per action: `| <YYYY-MM-DD HH:MM> | <role> | <action> | <result> |`.

## Separation of duties
- An agent never reviews, scores or approves its own work.
- The reviewer never edits code. The builder never edits `scorecard.md`.

## Evidence
- Every claim needs evidence: a query and its result, a pytest summary line, or `file:line`.
- "Done" means tests ran and passed, not that code was written.

## Gates
- Gate 1 (brief): a human approves `brief.md` before building starts.
- Gate 2 (quality): scorecard total at least 8 of 10 and no BLOCKER.
- Gate 3 (release): a human reviews the pull request and merges it.
- At most 3 build and review loops per feature, then escalate to the human.

## Cost and safety
- Use `LIMIT` and sampling when profiling. No warehouse resizing or creation.
- Do not create tasks, alerts, schedules or automations unless the brief says so.
- Never write secrets into any file (`.env` is git-ignored). No em dashes. No empty files.
