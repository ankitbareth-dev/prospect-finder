import hashlib
import logging
import secrets

from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return password_hash.verify(password, hashed_password)
    except (UnknownHashError, HashVerificationError):
        logging.getLogger(__name__).error("Unable to verify stored password hash")
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
