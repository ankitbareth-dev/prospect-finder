import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from prospect_finder.core.database import SessionLocal
from prospect_finder.core.security import hash_password
from prospect_finder.modules.auth.models import Admin
from prospect_finder.modules.auth.repository import get_admin_by_email
from prospect_finder.modules.auth.schemas import AdminEmail


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin account.")
    parser.add_argument("--email", required=True, help="Admin email address")
    args = parser.parse_args()
    try:
        email = AdminEmail(email=args.email).email
    except ValidationError:
        parser.error("Invalid admin email address.")

    password = getpass("Enter admin password: ")
    confirm_password = getpass("Confirm admin password: ")

    if password != confirm_password:
        parser.error("Passwords do not match.")

    if not password:
        parser.error("Password cannot be empty.")

    with SessionLocal() as db:
        existing_admin = get_admin_by_email(db, email)

        if existing_admin:
            parser.error("An admin with this email already exists.")

        admin = Admin(
            email=email,
            password_hash=hash_password(password),
        )

        db.add(admin)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            parser.error("Could not create admin. Check whether the email exists.")

    print("Admin created successfully!")


if __name__ == "__main__":
    main()
