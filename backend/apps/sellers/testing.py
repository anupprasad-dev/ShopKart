"""Test helper: gives a seller a complete store profile."""
from .models import SellerProfile


def make_store(user, **over):
    fields = dict(
        user=user,
        store_name=f"Store of {user.email.split('@')[0]}",
        support_phone="9876543210",
        address_line1="12 MG Road",
        city="Bhubaneswar",
        state="Odisha",
        pincode="751001",
    )
    fields.update(over)
    return SellerProfile.objects.create(**fields)
