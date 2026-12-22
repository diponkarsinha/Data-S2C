# Data-S2C

Simulated **source systems** for the Source-to-Contract (S2C) data platform
([ProjectS2C](https://github.com/diponkarsinha/ProjectS2C)).
A fictional procurement department sends data the way a real company does:
**files** from SAP and Ariba Contracts, a **database** in the warehouse system, an **API** from Ariba Sourcing
and a **stream** of supplier-risk events.

Everything runs as a **dry run** until the Azure pieces exist (the platform repo's Terraform):
the scripts print what they would send and send nothing.

## The 5 sources

| # | Source | How it sends data | Where it starts |
|---|---|---|---|
| 1 | SAP ERP | Files | [`data/initial/sap/`](data/initial/sap) |
| 2 | Ariba Contracts | Files | [`data/initial/ariba_contracts/`](data/initial/ariba_contracts) |
| 3 | Warehouse system (WMS) | Database: `dbo.goods_receipts` in Azure SQL | built from SAP po_items by `scripts/sql_source.py` |
| 4 | Ariba Sourcing | API: `GET /api/requests?page=n&updated_since=YYYY-MM-DD` (Azure Function), 5 new requests every day | `data/initial/ariba_sourcing/requests/`, served by `api/ariba_requests/` |
| 5 | Supplier risk agency | Stream: risk events to Event Hub | supplier VATs from SAP, sent by `scripts/send_risk_events.py` |
| 6 | Reference lists | Files, made by people | [`data/initial/reference/`](data/initial/reference) |

Every file in `data/initial/` and `data/generated/` is delivered to the data lake by `scripts/ingest_files.py`.

## Tables

| Source | Table | Format | Business owner (simulated) | Real-life cadence | New file each day here? |
|---|---|---|---|---|---|
| SAP | po_items | CSV | Procurement ops | Daily | yes |
| SAP | invoices | Parquet | Accounts payable | Daily | yes |
| SAP | suppliers | XML | Master data team | Daily (changes) | yes |
| SAP | fx_rates | XML | Treasury | Daily | yes |
| SAP | cost_centers | CSV | Finance controlling | Monthly | no, history only |
| Ariba Contracts | contracts | JSON | Contract managers | Daily | yes |
| Ariba Contracts | approvals | CSV | Contract managers | Daily | no, history only |
| WMS | goods_receipts | SQL table | Warehouse | Continuous | rows added and updated on each delivery |
| Ariba Sourcing | requests | JSON (3 pages of 100) | Category managers | Daily | served by the API, +5 rows a day |
| Ariba Sourcing | events | JSON | Category managers | Daily | no, history only |
| Supplier risk | risk_esg | JSON | External risk vendor | Weekly | no, history only |
| Supplier risk | risk events (v1, v2, v3) | JSON messages | External risk vendor | Continuous | sent by hand, in batches |
| Reference | categories | CSV | Procurement excellence | On change | no |
| Reference | savings_tracker | Excel | Category managers (manual) | Weekly | no |

## Folders

```
.github/workflows/   the robots: ingest, daily_delivery, deploy_api
api/ariba_requests/  Source 4: the Azure Function (requests_api.py, function_app.py, host.json, requirements.txt)
data/initial/        the history of each source, sent once (14 files)
data/generated/      daily files made by the generator; not stored in git
scripts/             generator, delivery, SQL source, API packer, risk events
tests/               45 tests
```

- [`data/initial/`](data/initial/README.md): first full delivery, one folder per source. Its README says which source is what.
- [`data/generated/`](data/generated/README.md): the 5 files of each day. Not in git: the same date always rebuilds the same bytes.
- `data/incoming/`: for a file delivered by hand. Watched by `scripts/ingest_files.py`, empty for now.

## Daily deltas and the scale test

`scripts/generate_delivery.py` builds one day's delta from `data/initial/`, in the same formats:
new PO lines (about 70 % on contract at the contract price, some with price variance, the rest maverick),
late lines (PO date 3 days back), changes to older lines (newer `AEDAT`, one deleted with `LOEKZ = L`),
one exact duplicate row, invoices for about 60 % of the new POs plus one credit note,
two suppliers that move city (SCD2 input), the month's FX rates, one new and one activated contract.
`NETWR = MENGE x NETPR / PEINH`; quantities and prices are drawn from the history, so values look like it.

The random seed is the date (and scale): the same date always gives the same bytes, so a delivery can be rebuilt and re-sent.

## Run it locally (dry runs, no Azure needed)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python scripts/generate_delivery.py --date 20261101 --days 7     # a week of deltas: 35 files in data/generated/
python scripts/generate_delivery.py --date 20261201 --scale 100  # scale test: 4,000 new lines in one day
DELIVER_DIR=data/generated python scripts/ingest_files.py        # Sources 1, 2: prints the lake plan
python scripts/sql_source.py --dry-run                           # Source 3: counts the goods receipts
scripts/build_api_package.sh build/ariba_api.zip                 # Source 4: builds the Function zip
python scripts/send_risk_events.py --count 5 --dry-run           # Source 5: prints 5 events
python -m pytest -q tests                                        # 45 tests
```

## The robots (GitHub Actions)

| Workflow | Starts on | What it does | Needs from Azure |
|---|---|---|---|
| `ingest.yml` | a push that changes `data/`, or Run workflow (`force_all` = backfill) | delivers the changed files, then upserts the WMS table; runs all tests in parallel | `LAKE_ACCOUNT`, `SQL_SERVER` (steps are skipped while empty) |
| `daily_delivery.yml` | 05:00 UTC when `DAILY_DELIVERY` is `on`, or Run workflow (date, days, scale) | makes the day on the runner, delivers it, upserts the WMS table; nothing is committed | `LAKE_ACCOUNT`, `SQL_SERVER` |
| `deploy_api.yml` | a push that changes `api/` | test, build the zip, smoke test (page 1 full, the page after the last empty, updated_since works), keep the zip 7 days, then deploy | `API_APP` (deploy is skipped while empty) |

All three log in with OIDC (no stored secret), using the repo variables `INGEST_CLIENT_ID` and `AZURE_TENANT_ID`.
Without the Azure variables they stay green as dry runs.

Pinned packages: pyarrow 26.0.1, pytest 9.2.0, ruff 0.17.7, azure-eventhub 5.15.1, azure-identity 1.27.1
(`requirements.txt`); azure-functions 1.26.0 for the API (`api/ariba_requests/requirements.txt`); AzCopy 10.34.3 in the workflows.

## Still to do

- [ ] Source 5: an hourly `risk_events.yml` so the stream runs by itself
- [ ] A test for the generated suppliers file
- [ ] Part B: create the lake, Azure SQL, the Function App and Event Hub, then set the repo variables

## Security

- `.gitignore` keeps secrets and local files out
- Secret scanning and push protection are on
- Workflows log in with OIDC; firewall rules are opened per run and closed afterwards
