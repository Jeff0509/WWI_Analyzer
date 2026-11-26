"""SQL Server connection helpers for WideWorldImporters."""

from __future__ import annotations

import os
from pathlib import Path

import pyodbc


def connection_string() -> str:
    """Build a SQL authentication connection string from local settings."""
    settings = {}
    env_file = Path.cwd() / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.strip().partition("=")
            if separator and not key.startswith("#"):
                settings[key.strip()] = value.strip()

    keys = ("SQL_SERVER", "SQL_DATABASE", "SQL_USERNAME", "SQL_PASSWORD")
    values = {key: os.getenv(key, settings.get(key, "")) for key in keys}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise RuntimeError(f"Missing SQL settings: {', '.join(missing)}. Set them in .env.")

    def quote(value: str) -> str:
        return "{" + value.replace("}", "}}") + "}"

    driver = os.getenv("WWI_SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    return (
        f"DRIVER={quote(driver)};"
        f"SERVER={quote(values['SQL_SERVER'])};"
        f"DATABASE={quote(values['SQL_DATABASE'])};"
        f"UID={quote(values['SQL_USERNAME'])};"
        f"PWD={quote(values['SQL_PASSWORD'])};"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )


def connect() -> pyodbc.Connection:
    """Open a connection using the configured SQL Server login."""
    return pyodbc.connect(connection_string(), timeout=10)


def connection_info() -> dict[str, str]:
    """Return the connected database, login, and SQL Server name."""
    conn = connect()
    try:
        row = conn.cursor().execute(
            "SELECT DB_NAME(), SYSTEM_USER, @@SERVERNAME;"
        ).fetchone()
        if row is None:
            raise RuntimeError("SQL Server returned no connection details.")
        return {
            "database": str(row[0]),
            "login": str(row[1]),
            "server": str(row[2]),
        }
    finally:
        conn.close()


def list_tables() -> list[tuple[str, str]]:
    """List user tables as (schema, table) pairs."""
    conn = connect()
    try:
        rows = conn.cursor().execute(
            """
            SELECT s.name, t.name
            FROM sys.tables AS t
            INNER JOIN sys.schemas AS s ON s.schema_id = t.schema_id
            ORDER BY s.name, t.name;
            """
        ).fetchall()
        return [(str(row[0]), str(row[1])) for row in rows]
    finally:
        conn.close()
