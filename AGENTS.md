# WideWorldImporters project guidance

Before writing or changing analytics SQL, read [the SQL guide](metadata/sql-guidance.md) and [the data dictionary](metadata/README.md). Use [the schema catalog](metadata/catalog.json) to verify identifiers and relationships.

Keep runtime SQL generation within the approved query compiler. Extend its supported metrics, joins, and filters explicitly when adding capabilities. Use the configured read-only login and report permission errors. Keep credentials in the existing local configuration or process environment. Never copy them into tracked files, logs, or analysis output.

The SQL guide describes the wider analysis workflow. The web app executes a single parameterized SELECT per supported question. Keep session-level commands, such as SHOWPLAN and NOEXEC, out of the app's query path.
