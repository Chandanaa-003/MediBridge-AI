"""Private operational commands for MediBridge AI."""

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .auth import hash_password
from .database import SessionLocal
from .models import User, UserRole
from .schemas import UserCreate


def create_admin() -> int:
    """Create the one permitted development/admin account interactively."""
    db = SessionLocal()
    try:
        if db.scalar(select(User.id).where(User.role == UserRole.ADMIN)) is not None:
            print("Refusing to create admin: an ADMIN account already exists.", file=sys.stderr)
            return 1

        email = input("Admin email: ").strip()
        full_name = input("Admin name: ").strip()
        password = getpass.getpass("Admin password: ")
        password_confirmation = getpass.getpass("Confirm admin password: ")

        if password != password_confirmation:
            print("Passwords do not match.", file=sys.stderr)
            return 2

        try:
            payload = UserCreate(
                email=email,
                full_name=full_name,
                password=password,
                role=UserRole.ADMIN,
            )
        except ValidationError as exc:
            print(f"Invalid admin details: {exc}", file=sys.stderr)
            return 2

        if db.scalar(select(User.id).where(User.email == str(payload.email).lower())) is not None:
            print("Refusing to create admin: that email is already in use.", file=sys.stderr)
            return 1

        user = User(
            email=str(payload.email).lower(),
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            role=UserRole.ADMIN,
            hospital_id=None,
        )
        db.add(user)
        db.commit()
        print(f"Created ADMIN account for {user.email}.")
        return 0
    except IntegrityError:
        db.rollback()
        print("Refusing to create admin: the account conflicts with existing data.", file=sys.stderr)
        return 1
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="MediBridge AI private operational commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("create-admin", help="interactively create the first ADMIN account")
    args = parser.parse_args(argv)
    if args.command == "create-admin":
        return create_admin()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

