# fastapi-pagination-patterns

Three pagination styles over one deterministic dataset: offset/limit, keyset on the primary key, and keyset over a sorted key. The interesting part is what happens to a client when rows are inserted mid-walk.

## What is here

- `pagination/app.py` - `create_app(n_items)`: `GET /items` (offset/limit with `total` and `next_offset`), `GET /items/cursor` (`after` id, `next_cursor`, `has_more`), `GET /items/top` (keyset over score desc, id asc).
- `tests/test_pagination.py` - page contents and boundaries, 422 on invalid limits and offsets, both walks cover every row exactly once, keyset order is strict, and the cursor does not repeat or skip rows when a row is inserted.
- `demo.py` - walks all three styles, prints the validation responses, then inserts a row at the front and shows offset pagination repeating a row where the cursor does not.

## Run it

```
pip install fastapi httpx pytest
python3 -m pytest -q
python3 demo.py
```

## Real output (`python3 demo.py`, this machine)

```
dataset: 23 items, ids 1..23, score = (id*37) % 101

offset/limit, limit=6
  offset=0   ids=[1, 2, 3, 4, 5, 6] next_offset=6
  offset=6   ids=[7, 8, 9, 10, 11, 12] next_offset=12
  offset=12  ids=[13, 14, 15, 16, 17, 18] next_offset=18
  offset=18  ids=[19, 20, 21, 22, 23] next_offset=None
  walked 23 items, unique=23

cursor, limit=6
  after=0   ids=[1, 2, 3, 4, 5, 6] next_cursor=6
  after=6   ids=[7, 8, 9, 10, 11, 12] next_cursor=12
  after=12  ids=[13, 14, 15, 16, 17, 18] next_cursor=18
  after=18  ids=[19, 20, 21, 22, 23] next_cursor=None
  walked 23 items, unique=23
  offset and cursor walks identical: True

keyset over (score desc, id asc), limit=6
  [(19, 97), (8, 94), (16, 87), (5, 84), (13, 77), (2, 74)]
  [(21, 70), (10, 67), (18, 60), (7, 57), (15, 50), (4, 47)]
  [(23, 43), (12, 40), (1, 37), (20, 33), (9, 30), (17, 23)]
  [(6, 20), (14, 13), (3, 10), (22, 6), (11, 3)]
  walked 23 items, strictly ordered: True

validation
  /items?limit=0 -> 422
  /items?limit=101 -> 422
  /items?offset=-1 -> 422

stability: insert a row at the front, then keep paging the cursor
  cursor after=5 -> [999, 6, 7, 8, 9]
  offset=5 now -> [5, 6, 7, 8, 9] (one row repeated)
```

Tests: `9 passed, 1 warning in 0.32s` (the suite prints one Starlette deprecation warning about `httpx` in this environment; it does not affect results)

## What the numbers say

- Offset and cursor walks return identical id sequences on a static dataset, 23 rows in 4 pages of 6.
- The stability demo is the whole argument for keyset pagination: after inserting one row at the front, `offset=5` returns `[5, 6, 7, 8, 9]` and the client sees row 5 twice, while `after=5` returns `[999, 6, 7, 8, 9]` and skips nothing.
- `/items/top` shows keyset over a non-unique sort key: `(score, id)` is the cursor, so ties on score cannot cause repeats or gaps.
- Validation is declarative: `limit=0`, `limit=101` and `offset=-1` all return 422 before any handler runs.

## Limits

- The dataset lives in `app.state`, so this is a demo of the HTTP contract, not of a database. Real keyset pagination needs a matching composite index, which is the part that makes it fast.
- `/items/top` sorts the whole list on every request; that is fine for 23 rows and wrong for a table.
- No ETag/If-None-Match, no `Link` headers, no maximum total-count cost strategy (a real `count(*)` on a large table is often the slowest part of an offset endpoint).
