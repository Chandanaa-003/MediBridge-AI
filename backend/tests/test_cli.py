from app.auth import hash_password, verify_password
from app.cli import main
from app.database import SessionLocal
from app.models import User, UserRole


def test_create_admin_bootstrap(monkeypatch):
    answers = iter(["admin@medibridge.example.com", "MediBridge Admin"])
    passwords = iter(["secure-admin-123", "secure-admin-123"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    monkeypatch.setattr("getpass.getpass", lambda _: next(passwords))

    assert main(["create-admin"]) == 0

    with SessionLocal() as db:
        admin = db.query(User).filter(User.role == UserRole.ADMIN).one()
        assert admin.hospital_id is None
        assert admin.password_hash != "secure-admin-123"
        assert verify_password("secure-admin-123", admin.password_hash)


def test_create_admin_refuses_second_admin(monkeypatch):
    with SessionLocal() as db:
        db.add(User(email="existing@medibridge.example.com", full_name="Existing Admin", password_hash=hash_password("secure-admin-123"), role=UserRole.ADMIN))
        db.commit()
    monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(AssertionError("must not prompt")))
    assert main(["create-admin"]) == 1

