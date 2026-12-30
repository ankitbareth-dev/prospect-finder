from prospect_finder.modules.auth.repository import get_admin_credentials


def authenticate_admin(email: str, password: str) -> bool:
    admin = get_admin_credentials()

    return admin["email"] == email and admin["password"] == password
