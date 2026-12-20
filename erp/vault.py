"""Reversible, encrypted copies of kiosk PINs and passwords so an admin can look them up.

The login checks still use the one-way hashes; these copies are only for the admin's
"show" button. They are encrypted with a key derived from SECRET_KEY, so a copied
database file alone does not reveal them. If SECRET_KEY changes they can no longer be
read (the screen then says "not recorded") until the PIN/password is set again.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _fernet():
    key = hashlib.sha256(("mehran-prints-vault:" + settings.SECRET_KEY).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def seal(value):
    return _fernet().encrypt(value.encode()).decode() if value else ""


def unseal(token):
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return ""
