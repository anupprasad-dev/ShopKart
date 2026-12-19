"""
EncryptedTextField: text that is encrypted before it is written to the database
and decrypted when it is read back (Fernet: AES-128-CBC + HMAC).

A database leak or backup therefore does not expose PAN or bank account numbers.
The key comes from FIELD_ENCRYPTION_KEY in .env. If you lose or change that key,
the encrypted values can no longer be read, so keep a safe copy of it.
"""
import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


@lru_cache(maxsize=1)
def _fernet():
    key = getattr(settings, "FIELD_ENCRYPTION_KEY", "") or ""
    if key:
        return Fernet(key.encode())
    # Development fallback only (settings.py refuses an empty key when DEBUG=False)
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


class EncryptedTextField(models.TextField):
    description = "Text encrypted at rest"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value:
            return value
        return _fernet().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if not value:
            return value
        try:
            return _fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            raise ImproperlyConfigured(
                "Could not decrypt a stored value. Has FIELD_ENCRYPTION_KEY (or SECRET_KEY) changed?"
            )
