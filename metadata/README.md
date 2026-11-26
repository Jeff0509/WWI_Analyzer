# WideWorldImporters data dictionary

See [SQL analysis guidance](sql-guidance.md) for the project rules on writing queries, validating results, and reporting findings.

[catalog.json](catalog.json) records the schema visible to the configured SQL login. This guide adds business meanings and SQL generation rules. The live catalog determines which identifiers exist. The business interpretations draw on the [Microsoft WideWorldImporters OLTP catalog](https://learn.microsoft.com/en-us/sql/samples/wide-world-importers-oltp-database-catalog?view=sql-server-ver17).

## Table grain and vocabulary

| Area | Table(s) | Grain and meaning |
| --- | --- | --- |
| Sales | Orders / OrderLines | One customer order / one item line on an order. Use order dates for demand and order counts. |
| Sales | Invoices / InvoiceLines | One invoice or credit note / one billed line. Use invoice dates for billed sales. |
| Sales | Customers, CustomerCategories, BuyingGroups | One customer, customer category, or buying group respectively. A buying group is distinct from a classification. |
| Sales | CustomerTransactions | One customer financial posting. Use transaction types to distinguish invoices, payments and other postings. |
| Sales | SpecialDeals | One pricing rule. Eligibility can depend on customer, buying group, category, item, stock group and dates. |
| Purchasing | PurchaseOrders / PurchaseOrderLines | One order placed with a supplier / one item line on that order. |
| Purchasing | Suppliers, SupplierCategories, SupplierTransactions | One supplier, category, or supplier financial posting respectively. |
| Warehouse | StockItems / StockItemHoldings | One product / one current inventory record per product. |
| Warehouse | StockGroups / StockItemStockGroups | One product group / one product-to-group membership. |
| Warehouse | Colors, PackageTypes | One color or unit of packaging respectively. |
| Warehouse | StockItemTransactions | One movement posting for a product. Use transaction types for movement classification. |
| Warehouse | ColdRoomTemperatures, VehicleTemperatures | One temperature reading associated with a cold room or vehicle chiller. |
| Application | People | One person. Join using the key for the intended role, such as salesperson or customer contact. |
| Application | Cities, StateProvinces, Countries | One geographic entity per row. Follow city to state/province to country. |
| Application | DeliveryMethods, PaymentMethods, TransactionTypes | One lookup entry per method or transaction type. |
| Application | SystemParameters | Application configuration, generally outside the analytics scope. |
| Website | Customers, Suppliers, VehicleTemperatures | Application-facing views. Check their projected columns and grain before substituting them for base tables. |

## Rules for generating SQL

- **Sales amount:** Join `Sales.InvoiceLines.InvoiceID` to `Sales.Invoices.InvoiceID`. For billed totals including tax, sum `ExtendedPrice`. For billed totals excluding tax, sum `ExtendedPrice - TaxAmount`. For recorded gross profit, sum `LineProfit`. Say whether the answer includes credits. When the question asks for net sales, retain signed invoice line values and avoid reversing credits a second time. When it asks for invoices only, filter `IsCreditNote = 0`.
- **Orders vs invoices:** Join order lines to headers by `OrderID`. Count headers for order counts or count distinct order IDs if the query filters at line level. Joining order lines directly to invoice lines through their headers can multiply rows. Aggregate each side independently when comparing ordered and billed totals.
- **Customer roles:** On invoices, `CustomerID` is the customer placing the order and `BillToCustomerID` is the billing customer. For geography, use the delivery or postal city key according to the question.
- **Purchasing vs stock:** Join purchase lines to purchase orders by `PurchaseOrderID`. Distinguish ordered outers from received outers and from individual units. Use `Warehouse.StockItemHoldings.QuantityOnHand` for current stock and stock movement records for changes over time.
- **Product groups:** A stock item can belong to several groups. Use `EXISTS` for membership filters when totals should count each line once. Group totals can overlap.
- **History:** Use current tables by default. For an explicit point-in-time question, check whether the target supports `FOR SYSTEM_TIME AS OF` and whether the login can execute that query. Use business dates for event reporting rather than temporal validity or edit timestamps.
- **Query construction:** Use schema-qualified names, explicit columns, declared keys, and parameterized filter values. Join on every column of a composite foreign key in ordinal order. Use a left join when the report must preserve rows with missing optional lookups. Avoid selecting credential-related or personal contact columns unless specifically needed. Use read-only `SELECT` statements.
- **Dates and ambiguity:** Use half-open ranges for timestamp filters. Pick the date column matching the business event. For terms such as “sales,” “customer,” and “last year,” state the chosen metric, entity role, and date window. Sample data may end well before the present.

## Reading and refreshing the catalog

- `objects` provides table/view type and temporal role, plus the history table reference for a versioned table.
- `columns` gives types, nullability, ordering, identity and generated column flags, and descriptions or expressions when visible. For Unicode character types, divide a positive `max_length_bytes` by two to obtain the declared length. A value of `-1` denotes variable maximum length for types such as `nvarchar(max)`.
- `keys` has one row per column of a primary or unique constraint. `foreign_keys` has one row per column pair. Group both by their owning schema, object and constraint name.
- SQL Server filters metadata by permission. This login lacks database-wide `VIEW DEFINITION`, and descriptions were unavailable for the objects sampled. Treat the export as the schema visible to this login and check query access separately.

From the project root, run ` .\.venv\Scripts\python.exe export_dictionary.py ` to refresh the JSON. The exporter reads system catalogs only.
