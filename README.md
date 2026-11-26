# WWI Analyzer

See [the data dictionary](metadata/README.md) for the live schema export and rules for generating SQL from natural language.

The [SQL analysis guide](metadata/sql-guidance.md) directs repository work through AGENTS.md and is included in the configured model's interpretation prompt. The model receives the guide along with the question and relevant schema names. Python still controls which metrics and SQL are supported. The built-in interpreter uses fixed question patterns.

## Run the local web app

From this directory in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[web]'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501 and try an example from the sidebar. The app uses the existing SQL settings in the project’s .env file. The built-in interpreter supports the example question patterns without a model key.

For broader wording, set the process environment variables WWI_MODEL_URL (the full URL of a chat completions endpoint supporting JSON mode), WWI_MODEL_NAME, and WWI_MODEL_API_KEY (if required). The endpoint receives the question and relevant schema names. Python validates the returned request and constructs the parameterized SQL. The database credentials and query results stay in the local app.

A small Python CLI for connecting to the local SQL Server `WideWorldImporters` database with SQL Server Authentication.

## Requirements

- Python 3.10 or newer
- Microsoft ODBC Driver 18 for SQL Server
- A SQL Server login with permission to access the database

## Install and connect

In PowerShell, from this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m wwi_analyzer
```

The connection check prints the database, SQL Server name, and login used. To list the database's user tables, run:

```powershell
python -m wwi_analyzer --list-tables
```

Run the CLI from the project directory so it can read `.env`. Set `SQL_SERVER`, `SQL_DATABASE`, `SQL_USERNAME`, and `SQL_PASSWORD` there using unquoted values. Environment variables of the same names take precedence. Set `WWI_SQL_DRIVER` in the environment to override the default driver. The `.env` file is excluded by `.gitignore`.
