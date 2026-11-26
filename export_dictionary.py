"""Export the live SQL Server catalog without reading table rows."""

import json
from contextlib import closing
from pathlib import Path

from wwi_analyzer.db import connect

QUERIES = {
    "objects": """
        SELECT s.name AS [schema], o.name AS [name], o.type_desc AS [kind],
               t.temporal_type_desc AS temporal_role,
               OBJECT_SCHEMA_NAME(t.history_table_id) AS history_schema,
               OBJECT_NAME(t.history_table_id) AS history_table,
               CONVERT(nvarchar(max), ep.value) AS description
        FROM sys.objects o JOIN sys.schemas s ON s.schema_id = o.schema_id
        LEFT JOIN sys.tables t ON t.object_id = o.object_id
        LEFT JOIN sys.extended_properties ep ON ep.class = 1
            AND ep.major_id = o.object_id AND ep.minor_id = 0
            AND ep.name = N'MS_Description'
        WHERE o.type IN ('U', 'V') AND o.is_ms_shipped = 0
        ORDER BY s.name, o.name
    """,
    "columns": """
        SELECT s.name AS [schema], o.name AS [object], c.column_id AS ordinal,
               c.name, ty.name AS data_type, SCHEMA_NAME(ty.schema_id) AS type_schema,
               c.max_length AS max_length_bytes, c.precision, c.scale,
               c.is_nullable, c.is_identity, c.is_hidden,
               c.generated_always_type_desc, dc.definition AS default_expression,
               cc.definition AS computed_expression,
               CONVERT(nvarchar(max), ep.value) AS description
        FROM sys.columns c JOIN sys.objects o ON o.object_id = c.object_id
        JOIN sys.schemas s ON s.schema_id = o.schema_id
        JOIN sys.types ty ON ty.user_type_id = c.user_type_id
        LEFT JOIN sys.default_constraints dc ON dc.object_id = c.default_object_id
        LEFT JOIN sys.computed_columns cc ON cc.object_id = c.object_id
            AND cc.column_id = c.column_id
        LEFT JOIN sys.extended_properties ep ON ep.class = 1
            AND ep.major_id = c.object_id AND ep.minor_id = c.column_id
            AND ep.name = N'MS_Description'
        WHERE o.type IN ('U', 'V') AND o.is_ms_shipped = 0
        ORDER BY s.name, o.name, c.column_id
    """,
    "keys": """
        SELECT OBJECT_SCHEMA_NAME(k.parent_object_id) AS [schema],
               OBJECT_NAME(k.parent_object_id) AS [object], k.name, k.type_desc,
               ic.key_ordinal AS ordinal,
               COL_NAME(ic.object_id, ic.column_id) AS column_name
        FROM sys.key_constraints k JOIN sys.index_columns ic
            ON ic.object_id = k.parent_object_id AND ic.index_id = k.unique_index_id
        WHERE ic.key_ordinal > 0
        ORDER BY [schema], [object], k.name, ic.key_ordinal
    """,
    "foreign_keys": """
        SELECT fk.name, OBJECT_SCHEMA_NAME(fk.parent_object_id) AS from_schema,
               OBJECT_NAME(fk.parent_object_id) AS from_table,
               COL_NAME(fk.parent_object_id, fc.parent_column_id) AS from_column,
               OBJECT_SCHEMA_NAME(fk.referenced_object_id) AS to_schema,
               OBJECT_NAME(fk.referenced_object_id) AS to_table,
               COL_NAME(fk.referenced_object_id, fc.referenced_column_id) AS to_column,
               fc.constraint_column_id AS ordinal, fk.is_disabled, fk.is_not_trusted
        FROM sys.foreign_keys fk JOIN sys.foreign_key_columns fc
            ON fc.constraint_object_id = fk.object_id
        ORDER BY from_schema, from_table, fk.name, fc.constraint_column_id
    """,
}


def main():
    with closing(connect()) as connection, closing(connection.cursor()) as cursor:
        cursor.execute("""
            SELECT DB_NAME() AS [database],
                   HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION')
                       AS database_view_definition
        """)
        catalog = dict(zip((field[0] for field in cursor.description), cursor.fetchone()))
        for name, query in QUERIES.items():
            cursor.execute(query)
            fields = [field[0] for field in cursor.description]
            catalog[name] = [dict(zip(fields, row)) for row in cursor.fetchall()]
    if not catalog["objects"] or not catalog["columns"]:
        raise RuntimeError("The SQL login cannot see any table or view metadata.")
    output = Path(__file__).parent / "metadata" / "catalog.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(", ".join(f"{len(catalog[name])} {name}" for name in QUERIES))


if __name__ == "__main__":
    main()
