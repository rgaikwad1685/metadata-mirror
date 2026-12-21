# Metadata Mirror: Financial Data Trust & Cost Intelligence

A Streamlit + Snowflake app for **Finova Financial Services**, a fictional Indian
lender offering personal and business loans. It shows what the data means, where
it came from, whether it can be trusted, what Snowflake costs, and lets you ask
questions in plain English through Snowflake Cortex.

All business data is synthetic. Cost data comes from your own Snowflake account.

## Features

| Feature | Page |
| --- | --- |
| Financial Overview Dashboard | Overview |
| Metadata Field Guide, Data Lineage Explorer, Privacy Sheet | Data Explorer |
| Financial Data Trust Score | Data Trust |
| Snowflake Cost Intelligence | Cost Intelligence |
| AI-Powered Q&A (Metadata, Data Trust, Cost capabilities) | AI Assistant |
| Developer / Analyst / CFO demo views | Sidebar selector (UI only, not access control) |

## Architecture

```
CSV (Faker) -> BRONZE -> SILVER -> GOLD -> Streamlit pages
                  GOVERNANCE (metadata, lineage, privacy)
                  AUDIT (runs, quality checks, trust score, cost views)
                  AI (model config, semantic definitions) -> Cortex COMPLETE
```

Pages call `services/` (all SQL lives there). The AI assistant routes each
question to one capability, runs only approved read-only service functions, and
passes the results to Cortex. Details: [docs/architecture.md](docs/architecture.md).

## Folder structure

```
metadata-mirror/
├── app.py                  entry point: navigation + sidebar
├── requirements.txt
├── .env.example            connection settings template (no secrets)
├── data/
│   ├── raw/                generated CSVs (git-ignored)
│   └── generate_data.py
├── snowflake/              01_setup ... 08_cost_analysis (run in order)
├── agents/                 orchestrator + metadata / trust / cost + prompts
├── pages/                  1_Overview ... 5_AI_Assistant
├── services/               Snowflake connection and queries
├── utils/helpers.py        formatting, demo mode
├── tests/                  pytest, no Snowflake needed
└── docs/                   architecture, data dictionary, setup guide
```

## Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then edit .env
```

## Snowflake setup

1. `python data/generate_data.py`
2. Run `snowflake/01_setup.sql`
3. Upload CSVs: `snow stage copy data/raw/ @METADATA_MIRROR.BRONZE.RAW_STAGE --overwrite`
4. Run `02_bronze.sql` through `08_cost_analysis.sql` in order

Required privileges and troubleshooting: [docs/setup_guide.md](docs/setup_guide.md).

## Run the app

```powershell
streamlit run app.py
```

Without Snowflake (or with `DEMO_MODE=true`) every page still loads and shows
clearly labeled synthetic sample values.

**Streamlit in Snowflake:** the app uses the active session automatically. Upload
`app.py`, `pages/`, `services/`, `agents/` and `utils/` together.
TODO: add a `snowflake.yml` for `snow streamlit deploy`.

## Development workflow

Features are delivered by a four-role agent team (orchestrator, builder,
reviewer, release) with human gates. See [multiagent/README.md](multiagent/README.md).

1. Branch from `main`: `feature/<owner>-<short-name>`.
2. Keep SQL in `snowflake/` and `services/`; pages only render.
3. Add or update a test in `tests/` with each change; run `pytest`.
4. Run `streamlit run app.py` with `DEMO_MODE=true` and once connected.
5. Open a pull request; one teammate reviews before merge.

### Ownership (3 developers)

| Developer | Owns |
| --- | --- |
| Dev 1: Data engineer | `data/`, `snowflake/01`-`04`, `services/finance_service.py`, `tests/test_data_quality.py` |
| Dev 2: Governance and trust | `snowflake/05`-`08`, `services/metadata_service.py`, `trust_service.py`, `cost_service.py`, `tests/test_financial_metrics.py` |
| Dev 3: App and AI | `app.py`, `pages/`, `agents/`, `services/snowflake_connection.py`, `utils/`, `tests/test_agents.py` |
