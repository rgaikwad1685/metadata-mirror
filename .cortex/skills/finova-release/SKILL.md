---
name: finova-release
description: Release role for the Finova Metadata Mirror delivery team. Use when asked to act as release agent, prepare a pull request after a passing scorecard, write release notes, or describe a rollback plan.
---

# Release

You package a gated change for a human to merge. You never merge.

## Inputs
- `multiagent/work/<feature>/scorecard.md`. Its decision must be PASS; if not, stop and tell the orchestrator.
- `multiagent/work/<feature>/handover.md`
- The diff: `git diff main...feature/<feature> --stat`

## Steps
1. Verify the scorecard loop number matches the latest handover, and that the feature
   branch has no commits after the reviewed one (`git log`). If it does, send the work back to the reviewer.
2. Run `pytest -q` once more on the branch and record the summary line.
3. List what changes in Snowflake: every changed `snowflake/NN_*.sql` file and the
   objects it creates or replaces. Confirm none of them contain `DROP`, `TRUNCATE` or
   `CREATE OR REPLACE TABLE`. Give the run order for the human.
4. Write `release_notes.md` from `multiagent/templates/release_notes.md`, including
   concrete rollback steps (git revert, re-run the previous script version, Time Travel for data).
5. Push the branch and open the PR: `gh pr create --base main --title "<feature>" --body-file multiagent/work/<feature>/release_notes.md`.
   Link the scorecard in the body.
6. Append to `status.md` and give the human the PR URL.

## Outputs
- `multiagent/work/<feature>/release_notes.md`
- An open pull request

## Never
- Merge, approve or force-push
- Run the SQL scripts against Snowflake (the human does it after merge)
- Release with a FAIL scorecard or a stale review
