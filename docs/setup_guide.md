# Setup Guide

## 1. Python environment

```powershell
cd C:\Users\RanjeetGaikwad\Downloads\finova\metadata-mirror
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Configure the connection

```powershell
Copy-Item .env.example .env
```

Edit `.env` with your account, user, role and an existing warehouse. Use either
`SNOWFLAKE_PASSWORD` or `SNOWFLAKE_AUTHENTICATOR=externalbrowser`, not both.
Set `DEMO_MODE=true` to run the UI without Snowflake.

## 3. Generate data

```powershell
python data/generate_data.py
```

## 4. Build Snowflake objects

Run the scripts in order from Snowsight, VS Code or the Snowflake CLI
(`snow sql -f <file>`). Before `02_bronze.sql`, upload the CSVs:

```powershell
snow stage copy data/raw/ @METADATA_MIRROR.BRONZE.RAW_STAGE --overwrite
```

| Order | Script | Needs |
| --- | --- | --- |
| 1 | 01_setup.sql | CREATE DATABASE on the account |
| 2 | 02_bronze.sql | CSVs uploaded to the stage |
| 3 | 03_silver.sql | |
| 4 | 04_gold.sql | |
| 5 | 05_metadata.sql | |
| 6 | 06_quality_checks.sql | |
| 7 | 07_trust_score.sql | |
| 8 | 08_cost_analysis.sql | IMPORTED PRIVILEGES on the SNOWFLAKE database |
| - | Cortex | SNOWFLAKE.CORTEX_USER database role, model available in your region |

All scripts are re-runnable: tables use `IF NOT EXISTS`, seed data uses `MERGE`,
and only views and the procedure use `CREATE OR REPLACE`. No script drops data.

## 5. Run the app

```powershell
streamlit run app.py
```

## 6. Run tests

```powershell
pytest
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Sidebar says "not connected" | Open "Connection details" in the sidebar; check `.env` |
| Cost page shows demo values | Role lacks ACCOUNT_USAGE access (see step 4) |
| AI answers start with `[Demo mode]` | Not connected, or role lacks CORTEX_USER, or model not available |
| COPY loads 0 rows | File names in 02_bronze.sql must match the stage (`.csv.gz` vs `.csv`) |
