"""Mock Ariba requests API on Azure Functions (Python v2 model, Flex Consumption).

GET /api/requests?page=n  ->  100 rows a page, an empty "result" after the last page.
GET /api/requests?updated_since=YYYY-MM-DD&page=n  ->  only rows updated on or after that day.
The rows grow by NEW_PER_DAY every day after 31 Oct 2026 (see requests_api.all_rows).
Auth level FUNCTION: callers send the key in the x-functions-key header (ADF reads it from Key Vault).
"""

import json
import logging

import azure.functions as func
from requests_api import all_rows, get_page, load_rows, parse_page, parse_since, today_utc, updated_since

log = logging.getLogger(__name__)
app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)
SEED = load_rows()  # read once per instance; the seed pages ship inside the package


@app.route(route="requests", methods=["GET"])
def get_requests(req: func.HttpRequest) -> func.HttpResponse:
    try:
        page = parse_page(req.params.get("page"))
        since = parse_since(req.params.get("updated_since"))
    except ValueError as err:
        return func.HttpResponse(
            json.dumps({"error": str(err)}),
            status_code=400,
            mimetype="application/json",
        )
    rows = updated_since(all_rows(SEED, today_utc()), since)
    body = get_page(rows, page)
    log.info("requests page=%s since=%s rows=%s", page, since, len(body["result"]))
    return func.HttpResponse(
        json.dumps(body), status_code=200, mimetype="application/json"
    )
