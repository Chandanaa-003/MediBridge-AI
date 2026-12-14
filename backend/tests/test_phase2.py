from datetime import date, timedelta


def admin_payload():
    return {"email": "admin@medibridge.example.com", "full_name": "Test Admin", "password": "secure-pass-123", "role": "ADMIN"}


def hospital_payload(email="hospital@medibridge.example.com", name="Test Hospital"):
    return {"email": email, "full_name": "Hospital User", "password": "secure-pass-123", "role": "HOSPITAL", "hospital": {"name": name, "city": "Indianapolis", "state": "Indiana"}}


def token(client, payload):
    registration = client.post("/api/auth/register", json=payload)
    assert registration.status_code == 201, registration.json()
    email = payload["email"]
    return client.post("/api/auth/login", json={"email": email, "password": payload["password"]}).json()["access_token"]


def test_admin_hospital_crud_and_authorization(client):
    admin = token(client, admin_payload())
    hospital = client.post("/api/hospitals", json={"name": "Managed Hospital", "city": "Dayton", "state": "Ohio"}, headers={"Authorization": f"Bearer {admin}"})
    assert hospital.status_code == 201
    assert client.put(f"/api/hospitals/{hospital.json()['id']}", json={"name": "Updated Hospital", "city": "Dayton", "state": "Ohio"}, headers={"Authorization": f"Bearer {admin}"}).status_code == 200
    user_token = token(client, hospital_payload())
    assert client.delete(f"/api/hospitals/{hospital.json()['id']}", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403


def test_inventory_and_stock_validation(client):
    admin = token(client, admin_payload())
    hospital = client.post("/api/hospitals", json={"name": "Stock Hospital", "city": "Muncie", "state": "Indiana"}, headers={"Authorization": f"Bearer {admin}"}).json()
    medicine = client.post("/api/medicines", json={"name": "Test Medicine", "generic_name": "Test Generic", "category": "Test", "strength": "10 mg", "dosage_form": "Tablet", "unit": "tablet"}, headers={"Authorization": f"Bearer {admin}"}).json()
    headers = {"Authorization": f"Bearer {admin}"}
    payload = {"hospital_id": hospital["id"], "medicine_id": medicine["id"], "batch_number": "B-001", "manufacturing_date": str(date.today() - timedelta(days=10)), "expiry_date": str(date.today() + timedelta(days=180)), "available_quantity": 0}
    assert client.post("/api/inventory/batches", json=payload, headers=headers).status_code == 201
    assert client.post("/api/inventory/batches", json=payload, headers=headers).status_code == 409
    stock_in = {"hospital_id": hospital["id"], "medicine_id": medicine["id"], "batch_id": 1, "transaction_type": "STOCK_IN", "quantity": 25}
    batch = client.get("/api/inventory/batches", headers=headers).json()["items"][0]
    stock_in["batch_id"] = batch["id"]
    assert client.post("/api/inventory/transactions", json=stock_in, headers=headers).status_code == 201
    stock_out = {**stock_in, "transaction_type": "STOCK_OUT", "quantity": 30}
    assert client.post("/api/inventory/transactions", json=stock_out, headers=headers).status_code == 409


def test_cross_hospital_inventory_is_forbidden(client):
    first = token(client, hospital_payload("first@medibridge.example.com", "First Hospital"))
    second = token(client, hospital_payload("second@medibridge.example.com", "Second Hospital"))
    first_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {first}"}).json()
    second_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {second}"}).json()
    assert first_me["hospital_id"] != second_me["hospital_id"]
    assert client.get(f"/api/hospitals/{first_me['hospital_id']}", headers={"Authorization": f"Bearer {second}"}).status_code == 403


def test_transaction_history_serializes_stock_movements(client):
    admin = token(client, admin_payload())
    headers = {"Authorization": f"Bearer {admin}"}
    hospital = client.post("/api/hospitals", json={"name": "History Hospital", "city": "Carmel", "state": "Indiana"}, headers=headers).json()
    medicine = client.post("/api/medicines", json={"name": "History Medicine", "generic_name": "History Generic", "category": "Test", "strength": "5 mg", "dosage_form": "Tablet", "unit": "tablet"}, headers=headers).json()
    batch = client.post("/api/inventory/batches", json={"hospital_id": hospital["id"], "medicine_id": medicine["id"], "batch_number": "HISTORY-001", "manufacturing_date": str(date.today() - timedelta(days=10)), "expiry_date": str(date.today() + timedelta(days=180)), "available_quantity": 0}, headers=headers).json()

    stock_in = client.post("/api/inventory/transactions", json={"hospital_id": hospital["id"], "medicine_id": medicine["id"], "batch_id": batch["id"], "transaction_type": "STOCK_IN", "quantity": 25}, headers=headers)
    stock_out = client.post("/api/inventory/transactions", json={"hospital_id": hospital["id"], "medicine_id": medicine["id"], "batch_id": batch["id"], "transaction_type": "STOCK_OUT", "quantity": 10}, headers=headers)
    assert stock_in.status_code == 201
    assert stock_out.status_code == 201

    history = client.get("/api/inventory/transactions?page_size=10", headers=headers)
    assert history.status_code == 200
    assert history.json()["total"] == 2
    assert {item["transaction_type"] for item in history.json()["items"]} == {"STOCK_IN", "STOCK_OUT"}
    assert all(item["batch_id"] == batch["id"] for item in history.json()["items"])

