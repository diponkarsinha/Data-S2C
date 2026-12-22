"""Paging logic of the mock Ariba requests API (no Azure imports, so pytest runs it locally).

GET /api/requests?page=n returns the same envelope the Ariba request files use:
{"result": [...up to 100 rows...], "meta": {"page", "page_size", "total", "next_page"}}
A page past the end returns "result": [] so a client can page "until an empty page".

The data grows by itself: the 300 seed rows (31 Oct 2026) plus NEW_PER_DAY new requests
for every day after that, up to today. Each day's rows come from dice seeded with the date,
so the same day always gives the same rows (like generate_delivery.py).
GET /api/requests?updated_since=YYYY-MM-DD returns only rows updated on or after that day.
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PAGE_SIZE = 100
NEW_PER_DAY = 5
SEED_DAY = date(2026, 10, 31)
DATA_DIR = Path(__file__).resolve().parent / "data"


def load_rows(data_dir: Path = DATA_DIR) -> list[dict]:
    """All request rows from the page files, in page order, without duplicates by request_id."""
    rows: list[dict] = []
    seen: set[str] = set()
    for path in sorted(data_dir.glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8"))["result"]:
            if row["request_id"] not in seen:
                seen.add(row["request_id"])
                rows.append(row)
    return rows


def rows_for_day(seed: list[dict], day: date) -> list[dict]:
    """The NEW_PER_DAY requests created on one day: copies of seed rows with new ids, dates and values."""
    rng = random.Random(f"requests-{day.isoformat()}")
    new = []
    for k in range(NEW_PER_DAY):
        base = rng.choice(seed)
        stamp = datetime(day.year, day.month, day.day, 8 + 2 * k).strftime("%Y-%m-%d %H:%M:%S")
        new.append(
            {
                **base,
                "request_id": f"REQ{day:%Y%m%d}{k + 1:02d}",
                "estimated_value": str(rng.randrange(5, 900) * 1000),
                "status": "Submitted",
                "created_at": stamp,
                "updated_at": stamp,
                "sla_due_date": (day + timedelta(days=14)).isoformat(),
                "linked_event_id": None,
            }
        )
    return new


def all_rows(seed: list[dict], today: date) -> list[dict]:
    """Seed rows, then each day's new rows from the day after SEED_DAY up to today."""
    rows = list(seed)
    day = SEED_DAY + timedelta(days=1)
    while day <= today:
        rows += rows_for_day(seed, day)
        day += timedelta(days=1)
    return rows


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def parse_page(raw: str | None) -> int:
    """page defaults to 1; anything that is not a whole number >= 1 is a client error."""
    if raw is None or raw == "":
        return 1
    if not raw.isdigit() or int(raw) < 1:
        raise ValueError(f"page must be a whole number >= 1, got {raw!r}")
    return int(raw)


def parse_since(raw: str | None) -> date | None:
    """updated_since is optional; when given it must be YYYY-MM-DD."""
    if raw is None or raw == "":
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise ValueError(f"updated_since must be YYYY-MM-DD, got {raw!r}") from None


def updated_since(rows: list[dict], since: date | None) -> list[dict]:
    """Only rows whose updated_at day is on or after since (all rows when since is None)."""
    if since is None:
        return rows
    return [r for r in rows if r["updated_at"][:10] >= since.isoformat()]


def get_page(rows: list[dict], page: int, page_size: int = PAGE_SIZE) -> dict:
    start = (page - 1) * page_size
    chunk = rows[start : start + page_size]
    has_next = start + page_size < len(rows)
    return {
        "result": chunk,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": len(rows),
            "next_page": page + 1 if has_next else None,
        },
    }
