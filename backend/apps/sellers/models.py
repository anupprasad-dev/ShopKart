from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from apps.products.utils import unique_slug
from apps.users.models import phone_validator

from .fields import EncryptedTextField
from .validators import mask


def default_commission():
    """Platform commission for a new seller (COMMISSION_PERCENT in .env, 10 by default)."""
    return Decimal(str(settings.COMMISSION_PERCENT))


class SellerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="store")

    # Public store details
    store_name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.TextField(max_length=1000, blank=True)
    logo = models.ImageField(upload_to="shopkart/stores/", blank=True)

    # Pickup address (private, used by delivery partners later)
    support_phone = models.CharField(max_length=10, validators=[phone_validator])
    address_line1 = models.CharField(max_length=200)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=60)
    pincode = models.CharField(max_length=6)

    # Business and payout details (private). PAN and account number are encrypted in the database.
    pan_number = EncryptedTextField(blank=True)
    gst_number = models.CharField(max_length=15, blank=True)
    bank_account_holder = models.CharField(max_length=120, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = EncryptedTextField(blank=True)
    bank_ifsc = models.CharField(max_length=11, blank=True)

    # Only an Admin can change this
    commission_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=default_commission,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("50"))],
        help_text="Percent of each sale kept by ShopKart.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("store_name"), name="unique_store_name_ci"),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:  # the slug is created once and never changes, so links keep working
            self.slug = unique_slug(SellerProfile, self.store_name, self.pk, 100)
        super().save(*args, **kwargs)

    @property
    def is_complete(self):
        """Enough information to start selling."""
        return all([self.store_name, self.support_phone, self.address_line1,
                    self.city, self.state, self.pincode])

    @property
    def payout_ready(self):
        """Enough information to be paid."""
        return all([self.pan_number, self.bank_account_holder,
                    self.bank_account_number, self.bank_ifsc])

    @property
    def pan_masked(self):
        return mask(self.pan_number)

    @property
    def bank_account_masked(self):
        return mask(self.bank_account_number)

    def __str__(self):
        return self.store_name
