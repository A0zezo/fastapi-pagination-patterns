import pytest
from fastapi.testclient import TestClient

from pagination import create_app


@pytest.fixture()
def client():
    return TestClient(create_app(57))


def test_first_page_offset(client):
    body = client.get("/items", params={"limit": 10, "offset": 0}).json()
    assert len(body["items"]) == 10
    assert body["items"][0]["id"] == 1
    assert body["total"] == 57
    assert body["next_offset"] == 10


def test_last_page_offset_has_no_next(client):
    body = client.get("/items", params={"limit": 10, "offset": 50}).json()
    assert len(body["items"]) == 7
    assert body["next_offset"] is None


def test_offset_past_the_end_is_empty(client):
    body = client.get("/items", params={"limit": 10, "offset": 500}).json()
    assert body["items"] == []
    assert body["next_offset"] is None


def test_invalid_limit_is_422(client):
    assert client.get("/items", params={"limit": 0}).status_code == 422
    assert client.get("/items", params={"limit": 101}).status_code == 422
    assert client.get("/items", params={"offset": -1}).status_code == 422


def test_offset_walk_covers_every_item_once(client):
    seen, offset = [], 0
    while True:
        body = client.get("/items", params={"limit": 7, "offset": offset}).json()
        seen.extend(it["id"] for it in body["items"])
        if body["next_offset"] is None:
            break
        offset = body["next_offset"]
    assert seen == list(range(1, 58))


def test_cursor_walk_covers_every_item_once(client):
    seen, after = [], 0
    while True:
        body = client.get("/items/cursor", params={"limit": 7, "after": after}).json()
        seen.extend(it["id"] for it in body["items"])
        if not body["has_more"]:
            assert body["next_cursor"] is None
            break
        after = body["next_cursor"]
    assert seen == list(range(1, 58))


def test_cursor_is_stable_when_rows_are_inserted_before_it(client):
    first = client.get("/items/cursor", params={"limit": 10}).json()
    last_id = first["items"][-1]["id"]
    client.app.state.items.insert(0, {"id": 1000, "name": "new", "score": 0})
    second = client.get("/items/cursor", params={"limit": 10, "after": last_id}).json()
    ids = [it["id"] for it in second["items"]]
    assert all(i > last_id for i in ids)                      # nothing repeats
    assert 1000 in ids                                        # the new row is new, so it shows up
    collected = [i for i in ids if i <= 57]
    after = second["next_cursor"]
    while after is not None:
        body = client.get("/items/cursor", params={"limit": 10, "after": after}).json()
        collected.extend(it["id"] for it in body["items"] if it["id"] <= 57)
        after = body["next_cursor"]
    assert collected == list(range(last_id + 1, 58))          # no original row skipped


def test_top_sorted_by_score_then_id(client):
    body = client.get("/items/top", params={"limit": 10}).json()
    rows = body["items"]
    assert rows[0]["score"] == 100
    keys = [(-r["score"], r["id"]) for r in rows]
    assert keys == sorted(keys)


def test_top_cursor_walk_is_complete_and_ordered(client):
    seen, params = [], {"limit": 9}
    while True:
        body = client.get("/items/top", params=params).json()
        seen.extend(body["items"])
        if not body["has_more"]:
            break
        params = {"limit": 9, **body["next_cursor"]}
    assert len(seen) == 57
    assert len({r["id"] for r in seen}) == 57
    keys = [(-r["score"], r["id"]) for r in seen]
    assert keys == sorted(keys)
