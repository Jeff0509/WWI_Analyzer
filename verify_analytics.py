"""Compare the three UI examples with independent live SQL queries."""

from contextlib import closing

from wwi_analyzer.analytics import compile_query, execute
from wwi_analyzer.db import connect
from wwi_analyzer.questions import EXAMPLES, local_request

REFERENCES = (
    """
    SELECT MONTH(i.InvoiceDate), SUM(l.ExtendedPrice) - SUM(l.TaxAmount)
    FROM Sales.Invoices i JOIN Sales.InvoiceLines l ON l.InvoiceID = i.InvoiceID
    WHERE YEAR(i.InvoiceDate) = 2015 GROUP BY MONTH(i.InvoiceDate)
    """,
    """
    SELECT TOP (5) CustomerID, COUNT_BIG(*) AS Orders
    FROM Sales.Orders
    GROUP BY CustomerID ORDER BY Orders DESC, CustomerID
    """,
    """
    SELECT StockItemID, QuantityOnHand
    FROM Warehouse.StockItemHoldings WHERE QuantityOnHand < 10
    """,
)


def main():
    with closing(connect()) as connection, closing(connection.cursor()) as cursor:
        for index, (question, reference) in enumerate(zip(EXAMPLES, REFERENCES)):
            rows, truncated = execute(compile_query(local_request(question)))
            actual = {
                row["Group"].month if index == 0 else row["ID"]: row["Value"]
                for row in rows
            }
            expected = {row[0]: row[1] for row in cursor.execute(reference)}
            if truncated or actual != expected:
                raise AssertionError(f"Generated result differs from reference for {question}")
            print(f"Matched reference ({len(rows)} rows): {question}")
    for request in (
        {"metric": "sales", "group": "product"},
        {"metric": "orders", "sql": "SELECT 1"},
        {"metric": "orders", "start": "2015-01-01"},
    ):
        try:
            compile_query(request)
        except ValueError:
            continue
        raise AssertionError("An unsupported request passed validation.")
    if "clarification" not in local_request("Show orders by shipping address"):
        raise AssertionError("An unsupported question did not request clarification.")
    rows, truncated = execute(compile_query({
        "metric": "orders", "start": "0001-01-01", "end": "0001-01-02",
    }))
    if rows or truncated:
        raise AssertionError("Expected an empty result for the out-of-range date.")


if __name__ == "__main__":
    main()
