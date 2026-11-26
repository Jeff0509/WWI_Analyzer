"""Interpret questions locally or through a configured chat completion endpoint."""

import json
import os
import re
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

EXAMPLES = (
    "Show monthly net billed sales excluding tax in 2015",
    "Which five customers placed the most orders?",
    "Which products have fewer than ten units on hand?",
)
NUMBERS = {"five": 5, "ten": 10}
LOCAL_PATTERNS = (
    (r"(?:show )?(?:(monthly) )?(?:net )?(?:billed )?sales(?: excluding tax)?(?: in (\d{4}))?", "sales"),
    (r"(?:show )?(?:(monthly) )?(?:order count|number of orders)(?: in (\d{4}))?", "orders"),
    (r"(?:which |show )?(five|ten|\d+) customers (?:placed the most orders|by order count)(?: in (\d{4}))?", "ranking"),
    (r"(?:which |show )?products (?:have |with )?(?:fewer than|below|under) (five|ten|\d+) units(?: on hand)?", "stock"),
    (r"(?:show )?(?:current inventory|units on hand)(?: (by product))?", "inventory"),
)


def local_request(question: str) -> dict:
    question = " ".join(question.lower().strip().rstrip("?.").split())
    for pattern, kind in LOCAL_PATTERNS:
        match = re.fullmatch(pattern, question)
        if not match:
            continue
        args = match.groups()
        if kind == "stock":
            return {"metric": "inventory", "group": "product", "below": number(args[0])}
        if kind == "inventory":
            return {"metric": kind, "group": "product" if args[0] else "total"}
        request = {"metric": "orders" if kind == "ranking" else kind}
        if kind == "ranking":
            request.update(group="customer", top=number(args[0]))
        elif args[0]:
            request["group"] = "month"
        if args[1]:
            year = int(args[1])
            if not 1 <= year < 9999:
                raise ValueError("Enter a year from 1 through 9998.")
            request.update(start=f"{year:04d}-01-01", end=f"{year + 1:04d}-01-01")
        return request
    return {"clarification": "Try one of the example questions or specify billed sales, order count, or current inventory. This app uses the built-in interpreter until a model is configured."}


def number(value: str) -> int:
    return NUMBERS[value] if value in NUMBERS else int(value)


def interpret(question: str) -> dict:
    if not question.strip() or len(question) > 2000:
        raise ValueError("Enter a question of up to 2,000 characters.")
    endpoint = os.getenv("WWI_MODEL_URL")
    if not endpoint:
        return local_request(question)
    model = os.getenv("WWI_MODEL_NAME")
    if not model:
        raise ValueError("Set WWI_MODEL_NAME when configuring a model endpoint.")
    metadata = Path("metadata")
    catalog = json.loads((metadata / "catalog.json").read_text(encoding="utf-8"))
    guidance = (metadata / "sql-guidance.md").read_text(encoding="utf-8-sig")
    objects = {"Invoices", "InvoiceLines", "Orders", "Customers", "StockItemHoldings", "StockItems"}
    fields = {"InvoiceDate", "InvoiceID", "ExtendedPrice", "TaxAmount", "OrderDate",
              "CustomerID", "CustomerName", "StockItemID", "StockItemName", "QuantityOnHand"}
    schema = sorted({f"{col['schema']}.{col['object']}.{col['name']}"
                     for col in catalog["columns"] if col["object"] in objects and col["name"] in fields})
    prompt = (
        "Return one JSON object. Interpret a WideWorldImporters question using ONLY these options. "
        "metric: sales (net billed excluding tax, including signed credits), orders (order count), "
        "inventory (current units on hand). group: total, month or customer for sales/orders; "
        "total or product for inventory. Optional start and end ISO dates for sales/orders, "
        "both required if filtering dates, end exclusive. Optional below integer for inventory. "
        "Optional top integer for customer/product rankings, always descending. "
        "Customer refers to the purchasing customer. If any requested measure, filter, or sort "
        "cannot be represented, or intent is ambiguous, return only a clarification string field. "
        "Do not return SQL or guess data dates. Relevant schema: " + ", ".join(schema)
        + "\n\nUse the project guide below to interpret business terminology and defaults. "
        "The JSON contract and supported options above take precedence. "
        "The guide's execution, retry, and reporting steps are outside your role. "
        "If a request needs an unsupported metric or workflow, return a clarification.\n\n"
        + guidance
    )
    headers = {"Content-Type": "application/json"}
    if token := os.getenv("WWI_MODEL_API_KEY"):
        headers["Authorization"] = f"Bearer {token}"
    payload = {"model": model, "messages": [
        {"role": "system", "content": prompt}, {"role": "user", "content": question},
    ], "response_format": {"type": "json_object"}}
    try:
        with urlopen(Request(endpoint, json.dumps(payload).encode(), headers), timeout=30) as response:
            result = json.loads(response.read())
        request = json.loads(result["choices"][0]["message"]["content"])
    except (URLError, TimeoutError, ValueError, IndexError, KeyError, TypeError) as exc:
        raise ValueError("The question interpreter could not respond. Check the model configuration or retry.") from exc
    if isinstance(request, dict):
        clarification = request.get("clarification")
        if request.keys() == {"clarification"} and isinstance(clarification, str) and clarification.strip():
            return {"clarification": clarification[:500]}
    return request
