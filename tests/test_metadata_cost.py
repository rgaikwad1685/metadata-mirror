"""Window 4 tests: metadata extraction, lineage, privacy and cost (no Snowflake needed)."""
import re
from pathlib import Path

import pandas as pd
import pytest

from services import cost_service, metadata_service

ROOT = Path(__file__).resolve().parents[1]
SQL05 = (ROOT / "snowflake" / "05_metadata.sql").read_text(encoding="utf-8")
SQL08 = (ROOT / "snowflake" / "08_cost_analysis.sql").read_text(encoding="utf-8")

# Recorded by SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES on 2026-12-31 (subset used by the chains).
LIVE_DEPENDENCIES = pd.DataFrame([
    ("BRONZE.RAW_CUSTOMERS", "SILVER.CUSTOMERS"), ("SILVER.CUSTOMERS", "GOLD.DIM_CUSTOMER"),
    ("BRONZE.RAW_LOANS", "SILVER.LOANS"), ("BRONZE.RAW_CUSTOMERS", "SILVER.LOANS"),
    ("SILVER.LOANS", "GOLD.FACT_LOAN"), ("SILVER.CUSTOMERS", "GOLD.FACT_LOAN"),
    ("BRONZE.RAW_PAYMENTS", "SILVER.PAYMENTS"), ("BRONZE.RAW_LOANS", "SILVER.PAYMENTS"),
    ("SILVER.PAYMENTS", "GOLD.FACT_PAYMENT"), ("SILVER.LOANS", "GOLD.FACT_PAYMENT"),
    ("GOLD.FACT_PAYMENT", "GOLD.MONTHLY_REVENUE"),
], columns=["SOURCE_OBJECT", "TARGET_OBJECT"])


def connected_but_failing(monkeypatch, module):
    monkeypatch.setattr(module, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(module, "is_connected", lambda: True)


# --- lineage ---

def test_pipeline_uses_real_object_names():
    names = {n for chain in metadata_service.PIPELINE_LINEAGE.values() for n in chain}
    assert {"GOLD.FACT_LOAN", "GOLD.FACT_PAYMENT", "GOLD.MONTHLY_REVENUE"} <= names
    assert not names & set(metadata_service.NAME_CORRECTIONS)  # FACT_LOANS etc. do not exist


def test_every_pipeline_edge_is_verified_against_recorded_dependencies():
    result = metadata_service.verify_lineage(metadata_service.pipeline_edges(), LIVE_DEPENDENCIES)
    assert set(result["STATUS"]) == {"VERIFIED", "LOAD_EDGE"}
    assert (result.loc[result["SOURCE_OBJECT"].str.endswith(".csv"), "STATUS"] == "LOAD_EDGE").all()


def test_unrecorded_edge_is_not_found_not_assumed():
    result = metadata_service.verify_lineage([("SILVER.PAYMENTS", "GOLD.FACT_REVENUE")], LIVE_DEPENDENCIES)
    assert result.iloc[0]["STATUS"] == "NOT_FOUND"
    assert "dashed" in metadata_service.lineage_to_dot(result)


def test_verify_lineage_with_no_dependencies_proves_nothing():
    result = metadata_service.verify_lineage(metadata_service.pipeline_edges(), pd.DataFrame())
    assert "VERIFIED" not in set(result["STATUS"])


@pytest.mark.parametrize("src,tgt", metadata_service.pipeline_edges() + [
    ("BRONZE.RAW_CUSTOMERS", "SILVER.LOANS"), ("BRONZE.RAW_LOANS", "SILVER.PAYMENTS")])
def test_lineage_seed_declares_every_recorded_edge(src, tgt):
    assert f"('{src}','{tgt}'" in SQL05


def test_lineage_is_object_level_only():
    assert "column" not in " ".join(metadata_service.verify_lineage([], None).columns).lower()
    assert "column" not in " ".join(metadata_service.get_object_dependencies().columns).lower()


def test_pipeline_has_seven_object_edges_and_three_load_edges():
    edges = metadata_service.pipeline_edges()
    load = [e for e in edges if e[0].endswith(".csv")]
    assert (len(edges), len(load), len(edges) - len(load)) == (10, 3, 7)


# --- field guide coverage of the 08 cost views (scorecard F2, brief D2) ---

def _split_top_level(text: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return parts + [cur]


def view_columns_08() -> dict[str, list[str]]:
    """Output column names of every view in 08_cost_analysis.sql, parsed from the SQL itself."""
    body = re.sub(r"/\*.*?\*/|--[^\n]*", "", SQL08, flags=re.S)
    views = {}
    for name, rest in re.findall(r"CREATE OR REPLACE VIEW (\w+)[^\n]*?\bAS\s*\n(.*?)(?=CREATE OR REPLACE VIEW|\Z)", body, re.S):
        select = re.search(r"SELECT\s+(.*?)\s+FROM\s", rest, re.S).group(1)  # first branch defines the names
        cols = []
        for expr in _split_top_level(select):
            alias = re.search(r"\bAS\s+(\w+)\s*$", expr.strip(), re.I)
            cols.append((alias.group(1) if alias else expr.strip().split(".")[-1]).upper())
        views[name.upper()] = cols
    return views


def field_guide_seed_keys() -> set[tuple[str, str, str]]:
    block = re.search(r"MERGE INTO FIELD_GUIDE t USING \((.*?)\) s ON", SQL05, re.S).group(1)
    return set(re.findall(r"\('(\w+)','(\w+)','(\w+)','", block))


def test_08_views_are_parsed():
    views = view_columns_08()
    assert set(views) == {"V_QUERY_CREDITS_DAILY", "V_EXPENSIVE_QUERIES", "V_USAGE_FRESHNESS",
                          "V_WAREHOUSE_CREDITS_DAILY", "V_CORTEX_CREDITS_DAILY"}
    assert views["V_USAGE_FRESHNESS"] == ["SOURCE_VIEW", "LATEST_START_TIME", "DOCUMENTED_LATENCY_MIN"]
    assert "BYTES_SPILLED" in views["V_EXPENSIVE_QUERIES"] and "CREDITS_IDLE" in views["V_WAREHOUSE_CREDITS_DAILY"]


@pytest.mark.parametrize("view,column", [(v, c) for v, cols in view_columns_08().items() for c in cols])
def test_every_08_view_column_has_field_guide_seed(view, column):
    assert ("AUDIT", view, column) in field_guide_seed_keys()


def test_cost_view_field_guide_credits_are_consumption_not_billing():
    block = re.search(r"MERGE INTO FIELD_GUIDE t USING \((.*?)\) s ON", SQL05, re.S).group(1)
    credit_rows = re.findall(r"\('AUDIT','V_\w+','(\w*CREDITS\w*)','NUMBER','([^']*)'", block)
    assert credit_rows and all("bill" not in d.lower() or "not billing" in d.lower() for _, d in credit_rows)
    assert any("not billing" in d.lower() for _, d in credit_rows)


# --- field guide ---

def test_field_guide_marks_source_and_never_invents():
    columns = pd.DataFrame([
        {"TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "LOAN_ID", "DATA_TYPE": "TEXT",
         "IS_NULLABLE": "YES", "COMMENT": None},
        {"TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "STATUS", "DATA_TYPE": "TEXT",
         "IS_NULLABLE": "YES", "COMMENT": "Loan status"},
        {"TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "TENURE_MONTHS", "DATA_TYPE": "NUMBER",
         "IS_NULLABLE": "YES", "COMMENT": None},
    ])
    desc = pd.DataFrame([{"SCHEMA_NAME": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "LOAN_ID",
                          "BUSINESS_DESCRIPTION": "Unique loan reference", "EXAMPLE_VALUE": "L00001"}])
    guide = metadata_service.build_field_guide(columns, desc).set_index("COLUMN")
    assert guide.loc["LOAN_ID", "DESCRIPTION_SOURCE"] == "FIELD_GUIDE"
    assert guide.loc["STATUS", "DESCRIPTION_SOURCE"] == "COLUMN_COMMENT"
    assert guide.loc["TENURE_MONTHS", "DESCRIPTION_SOURCE"] == "NOT_DOCUMENTED"
    assert pd.isna(guide.loc["TENURE_MONTHS", "DESCRIPTION"])


def test_field_guide_empty_inputs():
    assert metadata_service.build_field_guide(pd.DataFrame(), None).empty


# --- privacy ---

CUSTOMER_COLUMNS = pd.DataFrame([{"TABLE_SCHEMA": s, "TABLE_NAME": t, "COLUMN_NAME": c}
                                 for s, t in [("GOLD", "DIM_CUSTOMER"), ("SILVER", "CUSTOMERS")]
                                 for c in ["FULL_NAME", "EMAIL", "PHONE", "CITY"]])
GRANTS = pd.DataFrame([{"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "GRANTEE": "SYSADMIN_CHILD",
                        "PRIVILEGE_TYPE": "OWNERSHIP"}])
CLASSES = pd.DataFrame([{"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "EMAIL",
                         "PRIVACY_CLASS": "PII", "HANDLING_RULE": "Mask"}])


def test_privacy_sheet_covers_name_email_phone_without_masking_claims():
    sheet = metadata_service.build_privacy_sheet(CLASSES, CUSTOMER_COLUMNS, pd.DataFrame(), GRANTS)
    assert set(sheet["COLUMN"]) == {"FULL_NAME", "EMAIL", "PHONE"}  # CITY is not sensitive
    assert (sheet["MASKING_POLICY"] == "None applied").all()
    email = sheet[(sheet["TABLE"] == "DIM_CUSTOMER") & (sheet["COLUMN"] == "EMAIL")].iloc[0]
    assert email["CLASSIFICATION_SOURCE"] == "GOVERNANCE.PRIVACY_CLASSIFICATION"
    assert email["ROLES_WITH_READ_ACCESS"] == "SYSADMIN_CHILD"
    silver = sheet[sheet["TABLE"] == "CUSTOMERS"]
    assert (silver["ROLES_WITH_READ_ACCESS"] == "Not verified").all()


def test_privacy_sheet_shows_attached_masking_policy():
    policies = pd.DataFrame([{"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "EMAIL",
                              "POLICY_NAME": "MASK_EMAIL", "POLICY_KIND": "MASKING_POLICY", "POLICY_STATUS": "ACTIVE"}])
    sheet = metadata_service.build_privacy_sheet(CLASSES, CUSTOMER_COLUMNS, policies, GRANTS)
    email = sheet[(sheet["TABLE"] == "DIM_CUSTOMER") & (sheet["COLUMN"] == "EMAIL")].iloc[0]
    assert email["MASKING_POLICY"] == "MASK_EMAIL" and "depends on the policy" in email["ACCESS_NOTE"]


def test_failed_policy_lookup_is_unknown_not_none():
    failed = pd.DataFrame(columns=["POLICY_NAME"]).assign(DATA_LABEL=metadata_service.UNAVAILABLE_LABEL)
    failed_grants = pd.DataFrame(columns=["GRANTEE"]).assign(DATA_LABEL=metadata_service.UNAVAILABLE_LABEL)
    sheet = metadata_service.build_privacy_sheet(CLASSES, CUSTOMER_COLUMNS, failed, failed_grants)
    assert sheet["MASKING_POLICY"].str.startswith("Unknown").all()
    assert sheet["ROLES_WITH_READ_ACCESS"].str.startswith("Unknown").all()


@pytest.mark.parametrize("schema,table", [("GOLD", "DIM_CUSTOMER"), ("SILVER", "CUSTOMERS"),
                                          ("BRONZE", "RAW_CUSTOMERS")])
@pytest.mark.parametrize("column", ["FULL_NAME", "EMAIL", "PHONE"])
def test_privacy_seed_classifies_customer_pii_in_every_layer(schema, table, column):
    assert f"('{schema}','{table}','{column}','PII'" in SQL05


# --- cost ---

def test_cost_sql_never_changes_warehouses_or_grants():
    body = re.sub(r"/\*.*?\*/|--[^\n]*", "", SQL08, flags=re.S).upper()
    for forbidden in ("ALTER WAREHOUSE", "GRANT ", "CREATE WAREHOUSE", "DROP ", "TRUNCATE"):
        assert forbidden not in body


@pytest.mark.parametrize("path", ["services/cost_service.py", "services/metadata_service.py", "agents/cost_agent.py",
                                  "pages/4_Cost_Intelligence.py", "pages/2_Data_Explorer.py"])
def test_services_pages_and_agent_never_alter_warehouses_or_grants(path):
    code = re.sub(r'"""[\s\S]*?"""|#[^\n]*', "", (ROOT / path).read_text(encoding="utf-8")).upper()
    for forbidden in (r"ALTER\s+WAREHOUSE", r"\bGRANT\s+[A-Z_, ]+\s+ON\b", r"\bGRANT\s+ROLE\b", r"\bREVOKE\s",
                      r"CREATE\s+(OR\s+REPLACE\s+)?WAREHOUSE", r"ALTER\s+USER", r"ALTER\s+ROLE"):
        assert not re.search(forbidden, code), f"{forbidden} in {path}"


def test_metering_views_are_isolated_in_section_2():
    section1, section2 = SQL08.split("Section 2")
    assert "WAREHOUSE_METERING_HISTORY" not in re.sub(r"/\*.*?\*/|--[^\n]*", "", section1, flags=re.S)
    assert "V_WAREHOUSE_CREDITS_DAILY" in section2 and "credits_attributed_compute_queries" in section2


def test_credits_are_not_presented_as_billing():
    assert "not a bill" in cost_service.CREDITS_NOTE.lower()
    assert "not a bill" in SQL08.lower() or "not billing" in SQL08.lower()


def test_source_status_available_delayed_unavailable():
    status = cost_service.source_status(
        latest={"QUERY_HISTORY": "t", "QUERY_ATTRIBUTION_HISTORY": "t"},
        lag_minutes={"QUERY_HISTORY": 3, "QUERY_ATTRIBUTION_HISTORY": 600},
        errors={"WAREHOUSE_METERING_HISTORY": "does not exist or not authorized"},
    ).set_index("SOURCE")["STATUS"]
    assert status["QUERY_HISTORY"] == "AVAILABLE"
    assert status["QUERY_ATTRIBUTION_HISTORY"] == "DELAYED"
    assert status["WAREHOUSE_METERING_HISTORY"] == "UNAVAILABLE"


def test_idle_share_from_metered_rows():
    metered = pd.DataFrame([{"WAREHOUSE_NAME": "WH", "CREDITS_COMPUTE": 2.0, "CREDITS_IDLE": 1.0},
                            {"WAREHOUSE_NAME": "WH", "CREDITS_COMPUTE": 2.0, "CREDITS_IDLE": 0.0},
                            {"WAREHOUSE_NAME": "OFF", "CREDITS_COMPUTE": 0.0, "CREDITS_IDLE": 0.0}])
    idle = cost_service.idle_by_warehouse(metered).set_index("WAREHOUSE_NAME")
    assert idle.loc["WH", "IDLE_SHARE"] == pytest.approx(0.25)
    assert pd.isna(idle.loc["OFF", "IDLE_SHARE"])
    assert cost_service.idle_by_warehouse(None).empty


def test_hints_recommend_review_only():
    settings = pd.DataFrame([
        {"WAREHOUSE_NAME": "A", "SIZE": "X-Small", "AUTO_SUSPEND": 600},
        {"WAREHOUSE_NAME": "B", "SIZE": "Large", "AUTO_SUSPEND": 60},
        {"WAREHOUSE_NAME": "C", "SIZE": "X-Small", "AUTO_SUSPEND": None},
        {"WAREHOUSE_NAME": "UNUSED", "SIZE": "4X-Large", "AUTO_SUSPEND": 3600},
    ])
    usage = pd.DataFrame([{"WAREHOUSE_NAME": n, "CREDITS_30D": c} for n, c in [("A", 5), ("B", 0.2), ("C", 1)]])
    idle = pd.DataFrame([{"WAREHOUSE_NAME": "A", "IDLE_SHARE": 0.5}])
    expensive = pd.DataFrame([{"QUERY_ID": "q1", "PARTITIONS_SCANNED": 950, "PARTITIONS_TOTAL": 1000,
                               "BYTES_SPILLED": 10}])
    hints = cost_service.get_optimization_hints(settings, usage, idle, expensive)
    text = "\n".join(hints)
    assert "auto-suspend on A" in text and "auto-suspend on C" in text
    assert "sizing for B" in text and "idle time on A" in text
    assert "Investigate query q1" in text and "spilled" in text
    assert "UNUSED" not in text
    assert all(h.startswith(("Review", "Investigate")) for h in hints)


def test_hints_empty_without_settings():
    assert cost_service.get_optimization_hints(pd.DataFrame()) == []


def test_expensive_query_limit_is_validated_and_capped(monkeypatch):
    seen = {}
    monkeypatch.setattr(cost_service, "run_query", lambda sql, params=None: seen.update(sql=sql, params=params) or pd.DataFrame())
    cost_service.get_expensive_queries(10_000)
    assert "LIMIT 100" in seen["sql"] and seen["params"] is None
    cost_service.get_daily_credits(-5)
    assert "DATEADD('day', -1," in seen["sql"]  # clamped to 1..90


def test_cost_windows_reject_non_integer_input():
    with pytest.raises(ValueError):
        cost_service.get_daily_credits("30); DROP TABLE x; --")


def test_cost_sql_has_no_negated_or_limit_binds():
    src = (ROOT / "services" / "cost_service.py").read_text(encoding="utf-8")
    assert "-?" not in src and "LIMIT ?" not in src


# --- fallbacks: unavailable is never shown as demo or zero ---

@pytest.mark.parametrize("fn", [cost_service.get_daily_credits, cost_service.get_monthly_credits,
                                cost_service.get_metered_credits_daily, cost_service.get_expensive_queries,
                                cost_service.get_top_warehouses])
def test_cost_query_error_is_unavailable(monkeypatch, fn):
    connected_but_failing(monkeypatch, cost_service)
    df = fn()
    assert df.empty and (df["DATA_LABEL"] == cost_service.UNAVAILABLE_LABEL).all()


@pytest.mark.parametrize("fn", [metadata_service.get_table_catalog, metadata_service.get_column_catalog,
                                metadata_service.get_object_dependencies, metadata_service.get_privacy_classification])
def test_metadata_query_error_is_unavailable(monkeypatch, fn):
    connected_but_failing(monkeypatch, metadata_service)
    df = fn()
    assert df.empty and "DATA_LABEL" in df


def test_not_connected_cost_data_is_labeled_demo(monkeypatch):
    monkeypatch.setattr(cost_service, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(cost_service, "is_connected", lambda: False)
    assert (cost_service.get_daily_credits()["DATA_LABEL"] == cost_service.DEMO_LABEL).all()
    assert (cost_service.get_source_status()["STATUS"] == "DEMO").all()


def test_connected_but_metering_denied_reports_unavailable(monkeypatch):
    monkeypatch.setattr(cost_service, "is_connected", lambda: True)
    monkeypatch.setattr(cost_service, "last_connection_error",
                        lambda: "SQL compilation error:\nObject does not exist or not authorized.")

    def fake(sql, params=None):
        if "V_USAGE_FRESHNESS" in sql:
            return pd.DataFrame([{"SOURCE_VIEW": "QUERY_HISTORY", "LATEST_START_TIME": "t", "LAG_MIN": 3},
                                 {"SOURCE_VIEW": "QUERY_ATTRIBUTION_HISTORY", "LATEST_START_TIME": "t", "LAG_MIN": 178}])
        return None
    monkeypatch.setattr(cost_service, "run_query", fake)
    status = cost_service.get_source_status().set_index("SOURCE")
    assert status.loc["WAREHOUSE_METERING_HISTORY", "STATUS"] == "UNAVAILABLE"
    assert status.loc["QUERY_ATTRIBUTION_HISTORY", "STATUS"] == "AVAILABLE"


# --- pages (AppTest, demo mode) ---

@pytest.mark.parametrize("page", ["2_Data_Explorer.py", "4_Cost_Intelligence.py"])
def test_page_renders_in_demo_mode(monkeypatch, page):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("DEMO_MODE", "true")
    at = AppTest.from_file(str(ROOT / "pages" / page), default_timeout=30).run()
    assert not at.exception
    texts = " | ".join(str(w.value) for w in at.warning)
    assert cost_service.DEMO_LABEL in texts


def test_cost_page_shows_unavailable_metering_when_connected(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from services import snowflake_connection
    monkeypatch.setattr(snowflake_connection, "get_session", lambda: object())
    monkeypatch.setattr(snowflake_connection, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(cost_service, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(cost_service, "is_connected", lambda: True)
    at = AppTest.from_file(str(ROOT / "pages" / "4_Cost_Intelligence.py"), default_timeout=30).run()
    assert not at.exception
    texts = " | ".join(str(w.value) for w in at.warning)
    assert "Unavailable: idle time needs WAREHOUSE_METERING_HISTORY" in texts
    assert cost_service.DEMO_LABEL not in texts


def test_explorer_page_shows_unavailable_when_connected_query_fails(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from services import snowflake_connection
    monkeypatch.setattr(snowflake_connection, "get_session", lambda: object())
    monkeypatch.setattr(snowflake_connection, "run_query", lambda *a, **k: None)
    connected_but_failing(monkeypatch, metadata_service)
    at = AppTest.from_file(str(ROOT / "pages" / "2_Data_Explorer.py"), default_timeout=30).run()
    assert not at.exception
    texts = " | ".join(str(w.value) for w in at.warning)
    assert metadata_service.UNAVAILABLE_LABEL in texts
    assert metadata_service.DEMO_LABEL not in texts
    privacy = [df.value for df in at.dataframe if "MASKING_POLICY" in df.value.columns][0]
    assert not (privacy["MASKING_POLICY"] == "None applied").any()  # failed lookup is never "None"
