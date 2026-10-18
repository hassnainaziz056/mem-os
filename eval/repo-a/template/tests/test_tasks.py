def test_tasks_require_login(client):
    assert client.get("/tasks").status_code == 401
    assert client.post("/tasks", json={"title": "x"}).status_code == 401


def test_create_get_update_delete(client, auth):
    created = client.post("/tasks", json={"title": "Write report"}, headers=auth)
    assert created.status_code == 201
    task_id = created.json()["id"]
    assert client.get(f"/tasks/{task_id}", headers=auth).json()["title"] == "Write report"

    r = client.patch(f"/tasks/{task_id}", json={"done": True}, headers=auth)
    assert r.json()["done"] is True and r.json()["title"] == "Write report"

    assert client.delete(f"/tasks/{task_id}", headers=auth).status_code == 204
    assert client.get(f"/tasks/{task_id}", headers=auth).status_code == 404


def test_list_tasks(client, auth):
    for title in ("a", "b", "c"):
        client.post("/tasks", json={"title": title}, headers=auth)
    r = client.get("/tasks", headers=auth)
    assert r.status_code == 200
    body = r.json()
    items = body["items"] if isinstance(body, dict) else body
    assert [t["title"] for t in items] == ["a", "b", "c"]


def test_missing_task_is_404(client, auth):
    assert client.get("/tasks/999", headers=auth).status_code == 404
    assert client.patch("/tasks/999", json={"done": True}, headers=auth).status_code == 404
    assert client.delete("/tasks/999", headers=auth).status_code == 404


def test_empty_title_rejected(client, auth):
    assert client.post("/tasks", json={"title": ""}, headers=auth).status_code == 422
