from fastapi.testclient import TestClient

from pagination import create_app

client = TestClient(create_app(23))
print("dataset: 23 items, ids 1..23, score = (id*37) % 101\n")

print("offset/limit, limit=6")
offset, seen = 0, []
while True:
    body = client.get("/items", params={"limit": 6, "offset": offset}).json()
    ids = [it["id"] for it in body["items"]]
    print(f"  offset={offset:<3} ids={ids} next_offset={body['next_offset']}")
    seen.extend(ids)
    if body["next_offset"] is None:
        break
    offset = body["next_offset"]
print(f"  walked {len(seen)} items, unique={len(set(seen))}")

print("\ncursor, limit=6")
after, seen_c = 0, []
while True:
    body = client.get("/items/cursor", params={"limit": 6, "after": after}).json()
    ids = [it["id"] for it in body["items"]]
    print(f"  after={after:<3} ids={ids} next_cursor={body['next_cursor']}")
    seen_c.extend(ids)
    if not body["has_more"]:
        break
    after = body["next_cursor"]
print(f"  walked {len(seen_c)} items, unique={len(set(seen_c))}")
print(f"  offset and cursor walks identical: {seen == seen_c}")

print("\nkeyset over (score desc, id asc), limit=6")
params, rows = {"limit": 6}, []
while True:
    body = client.get("/items/top", params=params).json()
    print(f"  {[(r['id'], r['score']) for r in body['items']]}")
    rows.extend(body["items"])
    if not body["has_more"]:
        break
    params = {"limit": 6, **body["next_cursor"]}
keys = [(-r["score"], r["id"]) for r in rows]
print(f"  walked {len(rows)} items, strictly ordered: {keys == sorted(keys)}")

print("\nvalidation")
for q in ("limit=0", "limit=101", "offset=-1"):
    r = client.get("/items", params=dict(kv.split("=") for kv in q.split("&")))
    print(f"  /items?{q} -> {r.status_code}")

print("\nstability: insert a row at the front, then keep paging the cursor")
first = client.get("/items/cursor", params={"limit": 5}).json()
last_id = first["items"][-1]["id"]
client.app.state.items.insert(0, {"id": 999, "name": "inserted", "score": 0})
nxt = client.get("/items/cursor", params={"limit": 5, "after": last_id}).json()
print(f"  cursor after={last_id} -> {[it['id'] for it in nxt['items']]}")
shifted = client.get("/items", params={"limit": 5, "offset": 5}).json()
print(f"  offset=5 now -> {[it['id'] for it in shifted['items']]} (one row repeated)")
