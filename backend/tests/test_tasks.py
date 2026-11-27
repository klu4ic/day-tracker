from datetime import date

TODAY = date.today().isoformat()


def test_create_update_archive(auth):
    r = auth.post("/api/tasks", json={"key": "posts", "name": "Пост в інсту", "kind": "check", "target": 1})
    assert r.status_code == 201
    task = r.json()
    assert task["position"] > 6

    assert auth.post("/api/tasks", json={"key": "posts", "name": "x", "kind": "check", "target": 1}).status_code == 409

    r = auth.patch(f"/api/tasks/{task['id']}", json={"name": "Пост", "color": "#29e7ff"})
    assert r.json()["name"] == "Пост" and r.json()["color"] == "#29e7ff"

    auth.put(f"/api/days/{TODAY}/posts", json={"value": 1})
    assert auth.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert "posts" not in [t["key"] for t in auth.get("/api/tasks").json()]
    # history survives archiving
    assert auth.get("/api/days").json()[TODAY]["posts"] == 1


def test_task_validation(auth):
    bad = [
        {"key": "Bad Key", "name": "x", "kind": "count", "target": 2},
        {"key": "ok", "name": "x", "kind": "check", "target": 3},
        {"key": "ok", "name": "x", "kind": "weird", "target": 1},
        {"key": "ok", "name": "x", "kind": "count", "target": 2, "color": "red"},
    ]
    for body in bad:
        assert auth.post("/api/tasks", json=body).status_code == 422, body


def test_reorder(auth):
    tasks = auth.get("/api/tasks").json()
    ids = [t["id"] for t in tasks][::-1]
    r = auth.put("/api/tasks/order", json={"ids": ids})
    assert [t["id"] for t in r.json()] == ids
