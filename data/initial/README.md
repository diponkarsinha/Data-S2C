# data/initial/ — the history of each source (sent once)

| Folder                 | Source                     | How it sends data |
|------------------------|----------------------------|-------------------|
| sap/                   | 1 · SAP ERP                | FILES |
| ariba_contracts/       | 2 · Ariba Contracts        | FILES |
| sap/po_items/          | 3 · Warehouse system (WMS) | DATABASE · scripts/sql_source.py turns the order lines into goods receipts in dbo.goods_receipts |
| ariba_sourcing/        | 4 · Ariba Sourcing         | API · requests/ is served by api/ariba_requests/ |
| supplier_risk/         | 5 · Supplier risk agency   | STREAM · scripts/send_risk_events.py sends risk events; risk_esg/ is its history file |
| reference/             | 6 · Reference lists        | FILES · made by people |

Every file here is also delivered to the data lake by scripts/ingest_files.py.
New daily files are made by scripts/generate_delivery.py into data/generated/.