import argparse
from getpass import getpass

from sqlalchemy import select

from prospect_finder.core.database import SessionLocal
from prospect_finder.core.security import hash_password
from prospect_finder.modules.auth.models import Admin


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an admin account.")
    parser.add_argument("--email", required=True, help="Admin email address")
    args = parser.parse_args()

    password = getpass("Enter admin password: ")
    confirm_password = getpass("Confirm admin password: ")

    if password != confirm_password:
        parser.error("Passwords do not match.")

    if not password:
        parser.error("Password cannot be empty.")

    with SessionLocal() as db:
        existing_admin = db.scalar(select(Admin).where(Admin.email == args.email))

        if existing_admin:
            parser.error("An admin with this email already exists.")

        admin = Admin(
            email=args.email,
            password_hash=hash_password(password),
        )

        db.add(admin)
        db.commit()

    print("Admin created successfully!")


if __name__ == "__main__":
    main()
