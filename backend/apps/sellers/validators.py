import re

from rest_framework import serializers

PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
GST_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
ACCOUNT_RE = re.compile(r"^\d{9,18}$")
PINCODE_RE = re.compile(r"^[1-9]\d{5}$")
STORE_NAME_RE = re.compile(r"^[\w &.'\-]{3,80}$")


def check(value, regex, message, upper=True):
    """Trims (and upper-cases) the value, then checks it against a pattern. Empty stays empty."""
    value = (value or "").strip()
    if upper:
        value = value.upper().replace(" ", "")
    if value and not regex.match(value):
        raise serializers.ValidationError(message)
    return value


def mask(value, keep=4):
    """'123456789012' -> 'XXXXXXXX9012'. Used so the full number is never sent to the browser."""
    if not value:
        return ""
    return "X" * max(len(value) - keep, 0) + value[-keep:]
