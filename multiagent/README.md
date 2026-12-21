# Multi-agent delivery team (Finova)

Four roles, each a project skill in `.cortex/skills/`. There is no ops role.

| Role | Skill | Does | Writes |
|---|---|---|---|
| Orchestrator | `$finova-orchestrator` | Plans building blocks B1 to B9, fans out scouts, writes the brief, routes | `brief.md`, `status.md` |
| Builder | `$finova-builder` | Implements the approved brief, adds tests, proves every AC | code, SQL, tests, `handover.md` |
| Reviewer | `$finova-reviewer` | Re-runs checks independently, scores the rubric, decides Gate 2 | `scorecard.md` |
| Release | `$finova-release` | Packages a passing change into a PR with rollback steps | `release_notes.md`, PR |

Team rules: [AGENTS.md](AGENTS.md). Scoring: [templates/rubric.md](templates/rubric.md).

## Flow

```
human request -> Orchestrator (brief) -> Gate 1: human approves
  -> Builder (handover) -> Reviewer (scorecard) -> Gate 2: >= 8/10, no BLOCKER
       FAIL -> back to Builder (max 3 loops)
       PASS -> Release (PR) -> Gate 3: human merges
```

Use a **new chat for each role** so no agent reviews its own work.

## Prompts to start

1. `$finova-orchestrator plan building block B6 (quality checks, trust score, Data Trust page)`
2. Edit `work/<feature>/brief.md`: set Gate 1 to `APPROVED by <name> on <date>`.
3. `$finova-builder implement multiagent/work/<feature>/brief.md, loop 1`
4. `$finova-reviewer score multiagent/work/<feature>/handover.md, loop 1`
5. `$finova-orchestrator route multiagent/work/<feature> after scorecard loop 1`
6. `$finova-release release multiagent/work/<feature>`

Feature work lives in `multiagent/work/<feature>/` (created by the orchestrator).
