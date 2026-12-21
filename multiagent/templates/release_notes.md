# Release notes: <feature id>

- Release agent run: <YYYY-MM-DD HH:MM>
- Branch: feature/<feature id>
- PR: <url>
- Scorecard that passed the gate: loop <n>, score <x>/10

## What changes
| File or Snowflake object | Change |
|---|---|
| <path or METADATA_MIRROR.SCHEMA.OBJECT> | new / altered |

## Tests that ran
- pytest: <summary line>
- Reviewer independent checks: <count> run, see scorecard loop <n>

## Deployment (human, after merge)
1. `git pull` on main
2. Run changed scripts in order: <for example `snow sql -f snowflake/06_quality_checks.sql`>
3. `CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS();`
4. `streamlit run app.py` and open the changed pages

## Rollback
1. <for example, `git revert <merge sha>` and push>
2. <re-run the previous version of the changed script; for data, Time Travel `AT(OFFSET => -3600)` or UNDROP>

## Open MINOR findings carried forward
- <id and text, or "None">
