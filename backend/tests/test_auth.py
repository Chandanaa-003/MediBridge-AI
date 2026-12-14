def registration_payload():
    return {"email": "ops@northstar.org", "full_name": "Avery Stone", "password": "secure-pass-123", "role": "HOSPITAL", "hospital": {"name": "Northstar Medical", "city": "Indianapolis", "state": "Indiana"}}


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_registration(client):
    response = client.post("/api/auth/register", json=registration_payload())
    assert response.status_code == 201
    assert response.json()["email"] == "ops@northstar.org"
    assert response.json()["hospital_id"] is not None


def test_login(client):
    client.post("/api/auth/register", json=registration_payload())
    response = client.post("/api/auth/login", json={"email": "ops@northstar.org", "password": "secure-pass-123"})
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_authenticated_me(client):
    client.post("/api/auth/register", json=registration_payload())
    token = client.post("/api/auth/login", json={"email": "ops@northstar.org", "password": "secure-pass-123"}).json()["access_token"]
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["full_name"] == "Avery Stone"

