# data/generated/

Daily deliveries made by `scripts/generate_delivery.py`. Not stored in git.

Each day gives 5 files, in the same layout as `data/initial/`:

- sap/po_items/sap_po_items_ekpo_<YYYYMMDD>.csv
- sap/invoices/sap_invoices_rseg_<YYYYMMDD>.parquet
- sap/suppliers/sap_suppliers_cremas_<YYYYMMDD>.xml
- sap/fx_rates/sap_fx_rates_tcurr_<YYYYMMDD>.xml
- ariba_contracts/contracts/ariba_contracts_<YYYYMMDD>.json

Make them locally:

    python scripts/generate_delivery.py --date 20261101 --days 7

The same date always gives the same files, so they are rebuilt, not stored.