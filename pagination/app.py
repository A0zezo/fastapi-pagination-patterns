"""Two pagination styles over the same dataset: offset/limit and keyset cursor."""
from __future__ import annotations

from fastapi import FastAPI, Query


def make_items(n_items: int = 57) -> list[dict]:
    """Deterministic dataset: ids 1..n, scores that are not monotone in id."""
    return [
        {"id": i, "name": f"item-{i:03d}", "score": (i * 37) % 101}
        for i in range(1, n_items + 1)
    ]


def create_app(n_items: int = 57) -> FastAPI:
    app = FastAPI(title="Pagination patterns", version="1.0.0")
    app.state.items = make_items(n_items)

    @app.get("/items")
    def list_offset(
        limit: int = Query(10, ge=1, le=100),
        offset: int = Query(0, ge=0),
    ):
        """Offset pagination: simple, but rows shift if data changes underneath."""
        items = app.state.items
        page = items[offset:offset + limit]
        next_offset = offset + limit
        return {
            "items": page,
            "total": len(items),
            "limit": limit,
            "offset": offset,
            "next_offset": next_offset if next_offset < len(items) else None,
        }

    @app.get("/items/cursor")
    def list_cursor(
        limit: int = Query(10, ge=1, le=100),
        after: int = Query(0, ge=0),
    ):
        """Keyset pagination: `after` is the last id the client has seen."""
        remaining = [it for it in app.state.items if it["id"] > after]
        page = remaining[:limit]
        has_more = len(remaining) > limit
        return {
            "items": page,
            "next_cursor": page[-1]["id"] if page and has_more else None,
            "has_more": has_more,
        }

    @app.get("/items/top")
    def list_top(
        limit: int = Query(5, ge=1, le=50),
        after_score: int | None = Query(None),
        after_id: int = Query(0),
    ):
        """Keyset over a sorted key (score desc, id asc) - the stable version."""
        rows = sorted(app.state.items, key=lambda it: (-it["score"], it["id"]))
        if after_score is not None:
            rows = [it for it in rows
                    if (-it["score"], it["id"]) > (-after_score, after_id)]
        page = rows[:limit]
        has_more = len(rows) > limit
        cursor = None
        if page and has_more:
            cursor = {"after_score": page[-1]["score"], "after_id": page[-1]["id"]}
        return {"items": page, "next_cursor": cursor, "has_more": has_more}

    return app


app = create_app()
