from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken


def revoke_user_sessions(user):
    """
    Logs a user out everywhere: every refresh token they hold is blacklisted.
    Used when an account is blocked, so they cannot quietly keep a session alive.
    (Their short-lived access token also stops working immediately because blocked
    users are rejected on every request.)
    """
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
