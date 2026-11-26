"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys

import pyodbc

from .db import connection_info, list_tables


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Connect to the local WideWorldImporters SQL Server database."
    )
    parser.add_argument(
        "--list-tables",
        action="store_true",
        help="also print the database's user tables",
    )
    args = parser.parse_args()

    try:
        info = connection_info()
        print(f"Connected to {info['database']} on {info['server']} as {info['login']}.")
        if args.list_tables:
            for schema, table in list_tables():
                print(f"{schema}.{table}")
        return 0
    except (pyodbc.Error, RuntimeError) as exc:
        print(f"Database connection failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
