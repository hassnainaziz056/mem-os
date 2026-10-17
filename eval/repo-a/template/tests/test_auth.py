def test_register_and_login(client):
    r = client.post("/auth/register", json={"username": "alice", "password": "password123"})
    assert r.status_code == 201 and r.json()["username"] == "alice"
    r = client.post("/auth/login", json={"username": "alice", "password": "password123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_duplicate_username_rejected(client):
    client.post("/auth/register", json={"username": "alice", "password": "password123"})
    r = client.post("/auth/register", json={"username": "alice", "password": "password456"})
    assert r.status_code == 409


def test_wrong_password_rejected(client):
    client.post("/auth/register", json={"username": "alice", "password": "password123"})
    assert client.post("/auth/login", json={"username": "alice", "password": "wrongpass1"}).status_code == 401


def test_me_requires_valid_token(client, auth):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert client.get("/auth/me", headers=auth).json()["username"] == "alice"
