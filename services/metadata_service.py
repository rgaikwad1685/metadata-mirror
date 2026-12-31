"""Field guide, lineage and privacy metadata.

Sources:
- Business descriptions, declared lineage, privacy classes: GOVERNANCE (seeded by 05_metadata.sql).
- Live structure: METADATA_MIRROR.INFORMATION_SCHEMA (tables, columns, comments, privileges).
- Verified dependencies and policies: SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES and
  POLICY_REFERENCES (latency up to about 3 hours).

Fallbacks: not connected -> labeled demo data; connected but the query failed -> empty
frame labeled UNAVAILABLE. Lineage is object-level only; no column-level lineage is claimed.
"""
import pandas as pd

from services.snowflake_connection import is_connected, run_query
from utils.helpers import DEMO_LABEL

DB = "METADATA_MIRROR"
UNAVAILABLE_LABEL = "LIVE DATA UNAVAILABLE - query failed"
CATALOG_SCHEMAS = ("BRONZE", "SILVER", "GOLD", "GOVERNANCE", "AI", "AUDIT")

# Requested pipeline chains, with the object names that actually exist in 04_gold.sql.
# The brief asked for GOLD.FACT_LOANS / FACT_PAYMENTS / FACT_REVENUE; the deployed views are
# FACT_LOAN, FACT_PAYMENT and MONTHLY_REVENUE (no FACT_REVENUE object exists).
PIPELINE_LINEAGE = {
    "customers": ["data/raw/customers.csv", "BRONZE.RAW_CUSTOMERS", "SILVER.CUSTOMERS", "GOLD.DIM_CUSTOMER"],
    "loans": ["data/raw/loans.csv", "BRONZE.RAW_LOANS", "SILVER.LOANS", "GOLD.FACT_LOAN"],
    "payments": ["data/raw/payments.csv", "BRONZE.RAW_PAYMENTS", "SILVER.PAYMENTS", "GOLD.FACT_PAYMENT",
                 "GOLD.MONTHLY_REVENUE"],
}
NAME_CORRECTIONS = {"GOLD.FACT_LOANS": "GOLD.FACT_LOAN", "GOLD.FACT_PAYMENTS": "GOLD.FACT_PAYMENT",
                    "GOLD.FACT_REVENUE": "GOLD.MONTHLY_REVENUE"}

# Columns treated as sensitive when not classified in GOVERNANCE.PRIVACY_CLASSIFICATION.
# CUSTOMER_NAME in the request is FULL_NAME in this project.
SENSITIVE_COLUMNS = {"FULL_NAME": "PII", "EMAIL": "PII", "PHONE": "PII", "PAN_NUMBER": "PII",
                     "DATE_OF_BIRTH": "PII"}


def _fallback(df, demo: pd.DataFrame) -> pd.DataFrame:
    if df is not None:
        return df
    if not is_connected():
        return demo.assign(DATA_LABEL=DEMO_LABEL)
    return demo.iloc[0:0].assign(DATA_LABEL=UNAVAILABLE_LABEL)


# --- Metadata extraction ---

def get_table_catalog():
    """Tables and views in METADATA_MIRROR with type, row count, last-altered time and comment."""
    df = run_query(f"""
        SELECT table_catalog AS database_name, table_schema, table_name, table_type, row_count,
               last_altered, comment
        FROM {DB}.INFORMATION_SCHEMA.TABLES
        WHERE table_schema IN ('BRONZE', 'SILVER', 'GOLD', 'GOVERNANCE', 'AI', 'AUDIT')
        ORDER BY table_schema, table_name
    """)
    return _fallback(df, pd.DataFrame([
        {"DATABASE_NAME": DB, "TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "TABLE_TYPE": "VIEW", "ROW_COUNT": None},
        {"DATABASE_NAME": DB, "TABLE_SCHEMA": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "TABLE_TYPE": "VIEW", "ROW_COUNT": None},
    ]))


def get_column_catalog(schema: str | None = None):
    """Every column with data type, nullability and column comment (INFORMATION_SCHEMA.COLUMNS)."""
    df = run_query(f"""
        SELECT table_catalog AS database_name, table_schema, table_name, column_name, ordinal_position,
               data_type, is_nullable, comment
        FROM {DB}.INFORMATION_SCHEMA.COLUMNS
        WHERE table_schema IN ('BRONZE', 'SILVER', 'GOLD', 'GOVERNANCE', 'AI', 'AUDIT')
          AND (? IS NULL OR table_schema = ?)
        ORDER BY table_schema, table_name, ordinal_position
    """, params=[schema, schema])
    return _fallback(df, pd.DataFrame([
        {"DATABASE_NAME": DB, "TABLE_SCHEMA": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "PRINCIPAL_AMOUNT",
         "ORDINAL_POSITION": 5, "DATA_TYPE": "NUMBER", "IS_NULLABLE": "YES", "COMMENT": None},
    ]))


def get_field_guide(table_name: str | None = None):
    """Business descriptions (GOVERNANCE.FIELD_GUIDE)."""
    sql = f"""
        SELECT schema_name, table_name, column_name, data_type, business_description, example_value
        FROM {DB}.GOVERNANCE.FIELD_GUIDE
        WHERE (? IS NULL OR table_name = ?)
        ORDER BY schema_name, table_name, column_name
    """
    df = run_query(sql, params=[table_name, table_name])
    return _fallback(df, pd.DataFrame([
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "FACT_LOAN", "COLUMN_NAME": "PRINCIPAL_AMOUNT",
         "BUSINESS_DESCRIPTION": "Amount lent to the customer, in INR."},
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "CREDIT_SCORE",
         "BUSINESS_DESCRIPTION": "Bureau-style score from 300 to 900."},
    ]))


def build_field_guide(columns_df: pd.DataFrame, descriptions_df: pd.DataFrame) -> pd.DataFrame:
    """Readable guide: every live column plus its description and where the description came from (pure).

    DESCRIPTION_SOURCE is FIELD_GUIDE, COLUMN_COMMENT or NOT_DOCUMENTED. Nothing is invented.
    """
    out_cols = ["SCHEMA", "TABLE", "COLUMN", "DATA_TYPE", "NULLABLE", "DESCRIPTION", "DESCRIPTION_SOURCE",
                "EXAMPLE_VALUE"]
    if columns_df is None or columns_df.empty:
        return pd.DataFrame(columns=out_cols)
    cols = columns_df.rename(columns={"TABLE_SCHEMA": "SCHEMA", "TABLE_NAME": "TABLE", "COLUMN_NAME": "COLUMN",
                                      "IS_NULLABLE": "NULLABLE"})
    desc = pd.DataFrame(columns=["SCHEMA", "TABLE", "COLUMN", "BUSINESS_DESCRIPTION", "EXAMPLE_VALUE"])
    if descriptions_df is not None and not descriptions_df.empty:
        desc = descriptions_df.rename(columns={"SCHEMA_NAME": "SCHEMA", "TABLE_NAME": "TABLE",
                                               "COLUMN_NAME": "COLUMN"})
        desc = desc[[c for c in ["SCHEMA", "TABLE", "COLUMN", "BUSINESS_DESCRIPTION", "EXAMPLE_VALUE"]
                     if c in desc.columns]].drop_duplicates(["SCHEMA", "TABLE", "COLUMN"])
    merged = cols.merge(desc, on=["SCHEMA", "TABLE", "COLUMN"], how="left")
    comment = merged["COMMENT"] if "COMMENT" in merged else pd.Series(None, index=merged.index)
    guide_desc = merged.get("BUSINESS_DESCRIPTION", pd.Series(None, index=merged.index))
    merged["DESCRIPTION"] = guide_desc.where(guide_desc.notna(), comment)
    merged["DESCRIPTION_SOURCE"] = [
        "FIELD_GUIDE" if pd.notna(g) else "COLUMN_COMMENT" if pd.notna(c) and str(c).strip() else "NOT_DOCUMENTED"
        for g, c in zip(guide_desc, comment)]
    for c in out_cols:
        if c not in merged:
            merged[c] = None
    return merged[out_cols].reset_index(drop=True)


# --- Lineage ---

def get_lineage(table_name: str | None = None):
    """Declared source -> target edges (GOVERNANCE.LINEAGE_MAP)."""
    sql = f"""
        SELECT source_object, target_object, transformation
        FROM {DB}.GOVERNANCE.LINEAGE_MAP
        WHERE (? IS NULL OR source_object ILIKE '%' || ? || '%' OR target_object ILIKE '%' || ? || '%')
        ORDER BY source_object, target_object
    """
    df = run_query(sql, params=[table_name, table_name, table_name])
    return _fallback(df, pd.DataFrame([
        {"SOURCE_OBJECT": "data/raw/loans.csv", "TARGET_OBJECT": "BRONZE.RAW_LOANS", "TRANSFORMATION": "COPY INTO"},
        {"SOURCE_OBJECT": "BRONZE.RAW_LOANS", "TARGET_OBJECT": "SILVER.LOANS", "TRANSFORMATION": "Type cast, dedupe"},
        {"SOURCE_OBJECT": "SILVER.LOANS", "TARGET_OBJECT": "GOLD.FACT_LOAN", "TRANSFORMATION": "Join customer"},
    ]))


def get_object_dependencies():
    """View -> referenced object edges Snowflake recorded (ACCOUNT_USAGE.OBJECT_DEPENDENCIES)."""
    df = run_query(f"""
        SELECT referenced_schema || '.' || referenced_object_name   AS source_object,
               referenced_object_domain                             AS source_type,
               referencing_schema || '.' || referencing_object_name AS target_object,
               referencing_object_domain                            AS target_type,
               dependency_type
        FROM SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES
        WHERE referencing_database = '{DB}' AND referenced_database = '{DB}'
        ORDER BY target_object, source_object
    """)
    return _fallback(df, pd.DataFrame([
        {"SOURCE_OBJECT": "SILVER.LOANS", "SOURCE_TYPE": "VIEW", "TARGET_OBJECT": "GOLD.FACT_LOAN",
         "TARGET_TYPE": "VIEW", "DEPENDENCY_TYPE": "BY_NAME"},
    ]))


def pipeline_edges() -> list[tuple[str, str]]:
    """Consecutive (source, target) pairs of every requested chain."""
    return [(a, b) for chain in PIPELINE_LINEAGE.values() for a, b in zip(chain, chain[1:])]


def verify_lineage(edges: list[tuple[str, str]], dependencies_df: pd.DataFrame) -> pd.DataFrame:
    """Check each expected edge against recorded dependencies (pure).

    VERIFIED: Snowflake records the dependency. LOAD_EDGE: a file -> Bronze COPY INTO, which
    OBJECT_DEPENDENCIES does not record (check 02_bronze.sql / COPY_HISTORY instead).
    NOT_FOUND: no recorded dependency; do not show it as proven lineage.
    """
    recorded = set()
    if dependencies_df is not None and not dependencies_df.empty:
        recorded = set(zip(dependencies_df["SOURCE_OBJECT"].str.upper(), dependencies_df["TARGET_OBJECT"].str.upper()))
    rows = []
    for src, tgt in edges:
        if src.lower().endswith(".csv"):
            status, evidence = "LOAD_EDGE", "COPY INTO in snowflake/02_bronze.sql; not tracked by OBJECT_DEPENDENCIES"
        elif (src.upper(), tgt.upper()) in recorded:
            status, evidence = "VERIFIED", "ACCOUNT_USAGE.OBJECT_DEPENDENCIES"
        else:
            status, evidence = "NOT_FOUND", "no recorded dependency"
        rows.append({"SOURCE_OBJECT": src, "TARGET_OBJECT": tgt, "STATUS": status, "EVIDENCE": evidence})
    return pd.DataFrame(rows, columns=["SOURCE_OBJECT", "TARGET_OBJECT", "STATUS", "EVIDENCE"])


def lineage_to_dot(lineage_df) -> str:
    """Build a Graphviz DOT string for st.graphviz_chart. Unverified edges are dashed."""
    if lineage_df is None or lineage_df.empty:
        return "digraph { }"
    cols = {c.upper(): c for c in lineage_df.columns}
    src, tgt = cols["SOURCE_OBJECT"], cols["TARGET_OBJECT"]
    status = cols.get("STATUS")
    edges = []
    for _, row in lineage_df.iterrows():
        style = " [style=dashed]" if status and row[status] == "NOT_FOUND" else ""
        a, b = str(row[src]).replace('"', "'"), str(row[tgt]).replace('"', "'")
        edges.append(f'  "{a}" -> "{b}"{style};')
    return "digraph {\n  rankdir=LR;\n  node [shape=box];\n" + "\n".join(edges) + "\n}"


# --- Privacy ---

def get_privacy_classification():
    """Columns tagged PII / CONFIDENTIAL / INTERNAL / PUBLIC (GOVERNANCE.PRIVACY_CLASSIFICATION)."""
    df = run_query(f"""
        SELECT schema_name, table_name, column_name, privacy_class, handling_rule
        FROM {DB}.GOVERNANCE.PRIVACY_CLASSIFICATION
        ORDER BY privacy_class, table_name, column_name
    """)
    return _fallback(df, pd.DataFrame([
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "COLUMN_NAME": "EMAIL", "PRIVACY_CLASS": "PII",
         "HANDLING_RULE": "Mask outside the risk team."},
    ]))


def get_policy_references():
    """Masking and row access policies attached in METADATA_MIRROR (ACCOUNT_USAGE.POLICY_REFERENCES)."""
    df = run_query(f"""
        SELECT ref_schema_name AS schema_name, ref_entity_name AS table_name, ref_column_name AS column_name,
               policy_name, policy_kind, policy_status
        FROM SNOWFLAKE.ACCOUNT_USAGE.POLICY_REFERENCES
        WHERE ref_database_name = '{DB}'
    """)
    return _fallback(df, pd.DataFrame(columns=["SCHEMA_NAME", "TABLE_NAME", "COLUMN_NAME", "POLICY_NAME",
                                               "POLICY_KIND", "POLICY_STATUS"]))


def get_object_privileges():
    """Direct grants on METADATA_MIRROR tables and views that the current role can see."""
    df = run_query(f"""
        SELECT table_schema AS schema_name, table_name, grantee, privilege_type
        FROM {DB}.INFORMATION_SCHEMA.TABLE_PRIVILEGES
        WHERE table_schema IN ('BRONZE', 'SILVER', 'GOLD')
        ORDER BY 1, 2, 3, 4
    """)
    return _fallback(df, pd.DataFrame([
        {"SCHEMA_NAME": "GOLD", "TABLE_NAME": "DIM_CUSTOMER", "GRANTEE": "DEMO_ROLE", "PRIVILEGE_TYPE": "OWNERSHIP"},
    ]))


def build_privacy_sheet(classification_df, columns_df, policies_df, privileges_df) -> pd.DataFrame:
    """One row per sensitive column with classification, masking policy and verified grants (pure).

    Roles listed are direct grants visible to the current role (SELECT or OWNERSHIP); inherited
    access through role hierarchy is NOT expanded, so the list is not a complete answer to
    "who can see this". With no masking policy, any role that can read the object sees raw values.
    """
    out_cols = ["SCHEMA", "TABLE", "COLUMN", "CLASSIFICATION", "CLASSIFICATION_SOURCE", "HANDLING_RULE",
                "MASKING_POLICY", "ROLES_WITH_READ_ACCESS", "ACCESS_NOTE"]
    rows = {}
    if classification_df is not None and not classification_df.empty:
        for _, r in classification_df.iterrows():
            rows[(r["SCHEMA_NAME"], r["TABLE_NAME"], r["COLUMN_NAME"])] = {
                "CLASSIFICATION": r["PRIVACY_CLASS"], "CLASSIFICATION_SOURCE": "GOVERNANCE.PRIVACY_CLASSIFICATION",
                "HANDLING_RULE": r.get("HANDLING_RULE")}
    if columns_df is not None and not columns_df.empty:
        for _, c in columns_df.iterrows():
            key = (c["TABLE_SCHEMA"], c["TABLE_NAME"], c["COLUMN_NAME"])
            cls = SENSITIVE_COLUMNS.get(str(c["COLUMN_NAME"]).upper())
            if cls and key not in rows and c["TABLE_SCHEMA"] in ("BRONZE", "SILVER", "GOLD"):
                rows[key] = {"CLASSIFICATION": cls, "CLASSIFICATION_SOURCE": "NAME_RULE (not in PRIVACY_CLASSIFICATION)",
                             "HANDLING_RULE": None}
    def failed(df):
        return df is None or ("DATA_LABEL" in df and (df["DATA_LABEL"] == UNAVAILABLE_LABEL).any()) or (
            "DATA_LABEL" in df and df.empty)

    policies_known, grants_known = not failed(policies_df), not failed(privileges_df)
    policies = {}
    if policies_df is not None and not policies_df.empty:
        for _, p in policies_df.iterrows():
            if str(p.get("POLICY_KIND", "")).upper() == "MASKING_POLICY":
                policies[(p["SCHEMA_NAME"], p["TABLE_NAME"], p["COLUMN_NAME"])] = p["POLICY_NAME"]
    grants = {}
    if privileges_df is not None and not privileges_df.empty:
        readable = privileges_df[privileges_df["PRIVILEGE_TYPE"].isin(["SELECT", "OWNERSHIP"])]
        for (schema, table), g in readable.groupby(["SCHEMA_NAME", "TABLE_NAME"]):
            grants[(schema, table)] = ", ".join(sorted(set(g["GRANTEE"])))
    out = []
    for (schema, table, column), info in sorted(rows.items()):
        policy = policies.get((schema, table, column))
        roles = grants.get((schema, table))
        if not policies_known:
            policy_text, note = "Unknown (policy lookup unavailable)", "Cannot confirm masking; treat as unmasked"
        elif policy:
            policy_text, note = policy, "Masking policy applied; unmasked visibility depends on the policy body"
        elif roles:
            policy_text, note = "None applied", "No masking policy: roles with read access see raw values"
        else:
            policy_text, note = "None applied", "No masking policy; no visible grants (cannot confirm who can read)"
        roles_text = roles or ("Not verified" if grants_known else "Unknown (grant lookup unavailable)")
        out.append({"SCHEMA": schema, "TABLE": table, "COLUMN": column, **info,
                    "MASKING_POLICY": policy_text, "ROLES_WITH_READ_ACCESS": roles_text, "ACCESS_NOTE": note})
    return pd.DataFrame(out, columns=out_cols)


def get_privacy_sheet():
    """Privacy Sheet from live classification, columns, policies and grants."""
    parts = [get_privacy_classification(), get_column_catalog(), get_policy_references(), get_object_privileges()]
    sheet = build_privacy_sheet(*parts)
    labels = {lbl for p in parts if "DATA_LABEL" in p for lbl in p["DATA_LABEL"].dropna().unique()}
    if labels:
        sheet["DATA_LABEL"] = "; ".join(sorted(labels))
    return sheet
