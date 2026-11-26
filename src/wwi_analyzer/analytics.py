"""Compile supported analytics requests into bounded, parameterized T-SQL."""

from contextlib import closing
from dataclasses import dataclass
from datetime import date

from .db import connect

ROW_LIMIT = 500
METRICS = {
    "sales": "Net billed sales excluding tax, including signed credits",
    "orders": "Number of customer orders",
    "inventory": "Current units on hand",
}


@dataclass(frozen=True)
class Query:
    sql: str
    parameters: tuple
    metric: str
    group: str
    period: str
    limit: int


def compile_query(request: dict) -> Query:
    allowed = {"metric", "group", "start", "end", "below", "top"}
    if not isinstance(request, dict) or request.keys() - allowed:
        raise ValueError("The question contains an unsupported query option.")
    metric = request.get("metric")
    group = request.get("group", "total")
    if metric not in ("sales", "orders", "inventory"):
        raise ValueError("Choose billed sales, order count, or current inventory.")
    groups = {
        "total": "",
        "month": "DATEFROMPARTS(YEAR(h.{date}), MONTH(h.{date}), 1)",
        "customer": "c.CustomerName, h.CustomerID",
        "product": "p.StockItemName, p.StockItemID",
    }
    supported = ("total", "month", "customer") if metric != "inventory" else ("total", "product")
    if group not in supported:
        raise ValueError("This metric does not support the requested grouping.")
    top = request.get("top")
    if top is not None and (type(top) is not int or not 1 <= top <= ROW_LIMIT or group not in ("customer", "product")):
        raise ValueError("Use a ranking of 1 to 500 customers or products.")

    date_column = {"sales": "InvoiceDate", "orders": "OrderDate"}.get(metric)
    if metric == "sales":
        source = "Sales.Invoices AS h JOIN Sales.InvoiceLines AS l ON l.InvoiceID = h.InvoiceID"
        measure = "SUM(l.ExtendedPrice - l.TaxAmount)"
    elif metric == "orders":
        source = "Sales.Orders AS h"
        measure = "COUNT_BIG(*)"
    else:
        source = "Warehouse.StockItemHoldings AS h"
        measure = "SUM(CONVERT(bigint, h.QuantityOnHand))"
    if group == "customer":
        source += " LEFT JOIN Sales.Customers AS c ON c.CustomerID = h.CustomerID"
    elif group == "product":
        source += " JOIN Warehouse.StockItems AS p ON p.StockItemID = h.StockItemID"

    filters = []
    parameters = []
    period = "All available dates" if date_column else "Current holdings"
    start, end = request.get("start"), request.get("end")
    if start is not None or end is not None:
        if not date_column or not isinstance(start, str) or not isinstance(end, str):
            raise ValueError("Provide both dates for sales or orders.")
        first, last = date.fromisoformat(start), date.fromisoformat(end)
        if first >= last:
            raise ValueError("The end date must be after the start date.")
        filters.append(f"h.{date_column} >= ? AND h.{date_column} < ?")
        parameters.extend((first, last))
        period = f"{first} to before {last}"
    below = request.get("below")
    if below is not None:
        if metric != "inventory" or type(below) is not int or not 0 <= below <= 2147483647:
            raise ValueError("Use a nonnegative whole number for the inventory threshold.")
        filters.append("h.QuantityOnHand < ?")
        parameters.append(below)

    grouping = groups[group].format(date=date_column)
    label = grouping.split(", ")[0] if group in ("customer", "product") else grouping
    if group == "customer":
        label = "COALESCE(c.CustomerName, CONCAT('Customer #', h.CustomerID))"
    limit = top or (1 if group == "total" else ROW_LIMIT)
    fetch = top or (1 if group == "total" else ROW_LIMIT + 1)
    sql = f"SELECT TOP ({fetch}) "
    if label:
        sql += f"{label} AS [Group], "
        if group in ("customer", "product"):
            sql += f"{grouping.split(', ')[1]} AS [ID], "
    sql += f"{measure} AS [Value], COUNT_BIG(*) AS [Records]\nFROM {source}"
    if filters:
        sql += "\nWHERE " + " AND ".join(filters)
    if grouping:
        sql += "\nGROUP BY " + grouping
        sql += "\nORDER BY " + ("[Group]" if group == "month" else "[Value] DESC, [ID]")
    return Query(sql, tuple(parameters), metric, group, period, limit)


def execute(query: Query) -> tuple[list[dict], bool]:
    with closing(connect()) as connection:
        connection.timeout = 15
        with closing(connection.cursor()) as cursor:
            cursor.execute(query.sql, query.parameters)
            fields = [field[0] for field in cursor.description]
            rows = cursor.fetchmany(query.limit + 1)
    return [dict(zip(fields, row)) for row in rows[:query.limit] if row[-1]], len(rows) > query.limit
