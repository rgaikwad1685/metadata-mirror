"""Snowflake connection helpers.

Order of preference:
1. Active Snowpark session (when running inside Streamlit in Snowflake).
2. st.connection("snowflake") using .env values or .streamlit/secrets.toml.
3. None -> the app falls back to demo mode instead of crashing.

Credentials are never hardcoded here.
"""
import os

from utils.helpers import is_demo_mode

_ENV_TO_PARAM = {
    "SNOWFLAKE_ACCOUNT": "account",
    "SNOWFLAKE_USER": "user",
    "SNOWFLAKE_PASSWORD": "password",
    "SNOWFLAKE_AUTHENTICATOR": "authenticator",
    "SNOWFLAKE_ROLE": "role",
    "SNOWFLAKE_WAREHOUSE": "warehouse",
    "SNOWFLAKE_DATABASE": "database",
    "SNOWFLAKE_SCHEMA": "schema",
}

_last_error = None


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


def _connection_params() -> dict:
    """Read connection settings from environment variables (empty values skipped)."""
    _load_dotenv()
    params = {}
    for env_name, param in _ENV_TO_PARAM.items():
        value = os.getenv(env_name, "").strip()
        if value:
            params[param] = value
    return params


def get_session():
    """Return a Snowpark Session, or None if Snowflake is not reachable."""
    global _last_error
    if is_demo_mode():
        return None

    # 1. Streamlit in Snowflake
    try:
        from snowflake.snowpark.context import get_active_session
        return get_active_session()
    except Exception:
        pass

    # 2. Local Streamlit: st.connection (cached by Streamlit)
    try:
        import streamlit as st
        conn = st.connection("snowflake", type="snowflake", **_connection_params())
        return conn.session()
    except Exception as exc:  # missing package, missing config, bad credentials...
        _last_error = str(exc)
        return None


def last_connection_error():
    return _last_error


def is_connected() -> bool:
    return get_session() is not None


def run_query(sql: str, params: list | None = None):
    """Run a read-only query and return a pandas DataFrame, or None on failure.

    Always pass user values through `params` (bind variables), never by
    formatting them into the SQL string.
    """
    global _last_error
    session = get_session()
    if session is None:
        return None
    try:
        return session.sql(sql, params=params).to_pandas()
    except Exception as exc:
        _last_error = str(exc)
        return None
