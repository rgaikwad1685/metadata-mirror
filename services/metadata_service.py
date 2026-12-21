"""Field guide, lineage and privacy metadata (GOVERNANCE schema)."""
import pandas as pd

from services.snowflake_connection import run_query
from utils.helpers import DEMO_LABEL

DB = "METADATA_MIRROR"


def _demo(df: pd.DataFrame) -> pd.DataFrame:
    df["data_label"] = DEMO_LABEL
    return df


def get_table_catalog():
    """Tables in METADATA_MIRROR with row counts and last-altered time."""
    df = run_query(f"""
        SELECT table_schema, table_name, table_type, row_count, last_altered, comment
        FROM {DB}.INFORMATION_SCHEMA.TABLES
        WHERE table_schema IN ('BRONZE', 'SILVER', 'GOLD')
        ORDER BY table_schema, table_name
    """)
    if df is not None:
        return df
    return _demo(pd.DataFrame([
        {"TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "TABLE_TYPE": "VIEW", "ROW_COUNT": None},
        {"TABLE_SCHEMA": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "TABLE_TYPE": "VIEW", "ROW_COUNT": None},
    ]))


def get_field_guide(table_name: str | None = None):
    """Business descriptions for every column (GOVERNANCE.FIELD_GUIDE)."""
    sql = f"""
        SELECT schema_name, table_name, column_name, data_type, business_description, example_value
        FROM {DB}.GOVERNANCE.FIELD_GUIDE
        WHERE (? IS NULL OR table_name = ?)
        ORDER BY schema_name, table_name, column_name
    """
    df = run_query(sql, params=[table_name, table_name])
    if df is not None:
        return df
    return _demo(pd.DataFrame([
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "PRINCIPAL_AMOUNT",
         "BUSINESS_DESCRIPTION": "Amount lent to the customer, in INR."},
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "CREDIT_SCORE",
         "BUSINESS_DESCRIPTION": "Bureau-style score from 300 to 900."},
    ]))


def get_lineage(table_name: str | None = None):
    """Source -> target edges (GOVERNANCE.LINEAGE_MAP)."""
    # TODO: optionally enrich with SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES.
    sql = f"""
        SELECT source_object, target_object, transformation
        FROM {DB}.GOVERNANCE.LINEAGE_MAP
        WHERE (? IS NULL OR source_object ILIKE '%' || ? || '%' OR target_object ILIKE '%' || ? || '%')
        ORDER BY source_object, target_object
    """
    df = run_query(sql, params=[table_name, table_name, table_name])
    if df is not None:
        return df
    return _demo(pd.DataFrame([
        {"SOURCE_OBJECT": "data/raw/loans.csv", "TARGET_OBJECT": "BRONZE.RAW_LOANS", "TRANSFORMATION": "COPY INTO"},
        {"SOURCE_OBJECT": "BRONZE.RAW_LOANS", "TARGET_OBJECT": "SILVER.LOANS", "TRANSFORMATION": "Type cast, dedupe"},
        {"SOURCE_OBJECT": "SILVER.LOANS", "TARGET_OBJECT": "GOLD.FACT_LOAN", "TRANSFORMATION": "Join customer"},
    ]))


def lineage_to_dot(lineage_df) -> str:
    """Build a Graphviz DOT string for st.graphviz_chart."""
    if lineage_df is None or lineage_df.empty:
        return "digraph { }"
    cols = {c.upper(): c for c in lineage_df.columns}
    src, tgt = cols["SOURCE_OBJECT"], cols["TARGET_OBJECT"]
    edges = [f'  "{row[src]}" -> "{row[tgt]}";' for _, row in lineage_df.iterrows()]
    return "digraph {\n  rankdir=LR;\n  node [shape=box];\n" + "\n".join(edges) + "\n}"


def get_privacy_sheet():
    """Columns tagged PII / CONFIDENTIAL / PUBLIC (GOVERNANCE.PRIVACY_CLASSIFICATION)."""
    df = run_query(f"""
        SELECT schema_name, table_name, column_name, privacy_class, handling_rule
        FROM {DB}.GOVERNANCE.PRIVACY_CLASSIFICATION
        ORDER BY privacy_class, table_name, column_name
    """)
    if df is not None:
        return df
    return _demo(pd.DataFrame([
        {"TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "PAN_NUMBER", "PRIVACY_CLASS": "PII",
         "HANDLING_RULE": "Mask outside the risk team."},
        {"TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "EMAIL", "PRIVACY_CLASS": "PII",
         "HANDLING_RULE": "Mask outside the risk team."},
    ]))
