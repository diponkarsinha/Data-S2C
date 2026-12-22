import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api" / "ariba_requests"))
from requests_api import PAGE_SIZE, get_page, load_rows, parse_page

PAGES = ROOT / "data" / "initial" / "ariba_sourcing" / "requests"


@pytest.fixture(scope="module")
def rows() -> list[dict]:
    return load_rows(PAGES)


def test_loads_every_request_once(rows):
    files_total = json.loads(min(PAGES.glob("*.json")).read_text())["meta"]["total"]
    assert len(rows) == files_total == 300
    assert len({r["request_id"] for r in rows}) == len(rows)


def test_full_pages_then_empty_page(rows):
    for page in (1, 2, 3):
        body = get_page(rows, page)
        assert len(body["result"]) == PAGE_SIZE
    assert get_page(rows, 3)["meta"]["next_page"] is None
    last = get_page(rows, 4)
    assert last["result"] == [] and last["meta"]["total"] == 300


def test_paging_returns_every_row_once(rows):
    """What ADF does: ask page 1, 2, ... until the result is empty."""
    got, page = [], 1
    while body := get_page(rows, page)["result"]:
        got += body
        page += 1
    assert [r["request_id"] for r in got] == [r["request_id"] for r in rows]


def test_same_shape_as_the_request_files(rows):
    first_file = json.loads(min(PAGES.glob("*.json")).read_text())
    assert get_page(rows, 1) == first_file


@pytest.mark.parametrize("raw,expected", [(None, 1), ("", 1), ("1", 1), ("7", 7)])
def test_parse_page_ok(raw, expected):
    assert parse_page(raw) == expected


@pytest.mark.parametrize("raw", ["0", "-1", "abc", "1.5"])
def test_parse_page_rejects_bad_values(raw):
    with pytest.raises(ValueError):
        parse_page(raw)


# --- the API grows by itself: NEW_PER_DAY new requests per day after the seed day ---
from datetime import date, timedelta

from requests_api import NEW_PER_DAY, SEED_DAY, all_rows, parse_since, rows_for_day, updated_since


def test_seed_day_is_just_the_seed(rows):
    assert all_rows(rows, SEED_DAY) == rows


def test_same_day_same_rows(rows):
    day = date(2026, 11, 5)
    assert rows_for_day(rows, day) == rows_for_day(rows, day)
    assert rows_for_day(rows, day) != rows_for_day(rows, day + timedelta(days=1))


def test_grows_every_day_with_unique_ids(rows):
    week = all_rows(rows, SEED_DAY + timedelta(days=7))
    assert len(week) == 300 + 7 * NEW_PER_DAY
    assert len({r["request_id"] for r in week}) == len(week)
    assert set(week[0]) == set(week[-1])  # new rows keep the same columns


def test_updated_since_returns_only_new_rows(rows):
    week = all_rows(rows, SEED_DAY + timedelta(days=7))
    newest = updated_since(week, SEED_DAY + timedelta(days=7))
    assert len(newest) == NEW_PER_DAY
    assert updated_since(week, None) == week


@pytest.mark.parametrize("raw,expected", [(None, None), ("", None), ("2026-11-01", date(2026, 11, 1))])
def test_parse_since_ok(raw, expected):
    assert parse_since(raw) == expected


@pytest.mark.parametrize("raw", ["01-11-2026", "yesterday", "2026-13-01"])
def test_parse_since_rejects_bad_values(raw):
    with pytest.raises(ValueError):
        parse_since(raw)
