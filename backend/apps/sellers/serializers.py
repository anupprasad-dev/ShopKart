import logging

from rest_framework import serializers

from apps.products.models import Product
from apps.products.serializers import check_image_upload
from apps.products.utils import THUMB, cloudinary_variant

from .constants import INDIAN_STATES
from .models import SellerProfile
from .validators import (
    ACCOUNT_RE, GST_RE, IFSC_RE, PAN_RE, PINCODE_RE, STORE_NAME_RE, check,
)

logger = logging.getLogger(__name__)

# Changing any of these needs the seller's password again
SENSITIVE_FIELDS = ("pan_number", "bank_account_number", "bank_account_holder", "bank_ifsc", "bank_name")
BANK_FIELDS = ("bank_account_holder", "bank_account_number", "bank_ifsc")


class StoreReadMixin(serializers.Serializer):
    """Fields shared by every serializer that shows a store."""

    logo_url = serializers.SerializerMethodField()

    def get_logo_url(self, obj):
        return cloudinary_variant(obj.logo.url, THUMB) if obj.logo else None


# ---------------------------------------------------------------- Seller (own store)
class SellerStoreSerializer(StoreReadMixin, serializers.ModelSerializer):
    logo = serializers.ImageField(write_only=True, required=False)
    remove_logo = serializers.BooleanField(write_only=True, default=False)
    # Secrets are write-only. The API only ever returns the masked version.
    pan_number = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=20)
    bank_account_number = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=30)
    pan_masked = serializers.CharField(read_only=True)
    bank_account_masked = serializers.CharField(read_only=True)
    is_complete = serializers.BooleanField(read_only=True)
    payout_ready = serializers.BooleanField(read_only=True)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True,
                                     style={"input_type": "password"})

    class Meta:
        model = SellerProfile
        fields = (
            "store_name", "slug", "description", "logo", "remove_logo", "logo_url",
            "support_phone", "address_line1", "address_line2", "city", "state", "pincode",
            "pan_number", "pan_masked", "gst_number",
            "bank_account_holder", "bank_name", "bank_account_number", "bank_account_masked", "bank_ifsc",
            "commission_percent", "is_complete", "payout_ready", "password",
        )
        read_only_fields = ("slug", "commission_percent")

    # ---- field checks
    def validate_store_name(self, value):
        value = " ".join(value.split())
        if not STORE_NAME_RE.match(value):
            raise serializers.ValidationError(
                "Store name must be 3 to 80 characters: letters, numbers, spaces and & . ' - only."
            )
        taken = SellerProfile.objects.filter(store_name__iexact=value)
        if self.instance:
            taken = taken.exclude(pk=self.instance.pk)
        if taken.exists():
            raise serializers.ValidationError("This store name is already taken.")
        return value

    def validate_logo(self, file):
        return check_image_upload(file)

    def validate_state(self, value):
        if value not in INDIAN_STATES:
            raise serializers.ValidationError("Select a valid state.")
        return value

    def validate_pincode(self, value):
        return check(value, PINCODE_RE, "Enter a valid 6-digit pincode.", upper=False)

    def validate_pan_number(self, value):
        return check(value, PAN_RE, "Enter a valid PAN, for example ABCDE1234F.")

    def validate_gst_number(self, value):
        return check(value, GST_RE, "Enter a valid 15-character GSTIN.")

    def validate_bank_account_number(self, value):
        return check(value, ACCOUNT_RE, "Account number must be 9 to 18 digits.", upper=False)

    def validate_bank_ifsc(self, value):
        return check(value, IFSC_RE, "Enter a valid IFSC code, for example SBIN0001234.")

    def validate_bank_account_holder(self, value):
        return " ".join(value.split())

    def validate_bank_name(self, value):
        return " ".join(value.split())

    # ---- whole-form checks
    def validate(self, attrs):
        password = attrs.pop("password", "")

        # A blank secret means "keep the saved one" (the API never sends secrets back)
        for field in ("pan_number", "bank_account_number"):
            if field in attrs and attrs[field] == "":
                attrs.pop(field)

        def current(field):
            return getattr(self.instance, field, "") if self.instance else ""

        changed = any(f in attrs and attrs[f] != current(f) for f in SENSITIVE_FIELDS)
        if changed:
            user = self.context["request"].user
            if not password:
                raise serializers.ValidationError(
                    {"password": "Enter your password to add or change PAN or bank details."}
                )
            if not user.check_password(password):
                raise serializers.ValidationError({"password": "Incorrect password."})

        # Bank details are all-or-nothing
        effective = {f: attrs.get(f, current(f)) for f in BANK_FIELDS}
        if any(effective.values()):
            errors = {f: "Required when you add bank details." for f, v in effective.items() if not v}
            if errors:
                raise serializers.ValidationError(errors)
        return attrs

    # ---- save
    def create(self, validated_data):
        validated_data.pop("remove_logo", None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        remove = validated_data.pop("remove_logo", False)
        new_logo = validated_data.get("logo")
        if remove and not new_logo:
            validated_data["logo"] = None
        storage, old_name = instance.logo.storage, instance.logo.name
        instance = super().update(instance, validated_data)
        if old_name and (new_logo or remove):  # do not leave the old file behind on Cloudinary
            try:
                storage.delete(old_name)
            except Exception:
                logger.exception("Could not delete old logo %s", old_name)
        return instance


# ---------------------------------------------------------------- Public store page
class PublicStoreSerializer(StoreReadMixin, serializers.ModelSerializer):
    member_since = serializers.DateTimeField(source="user.date_joined", read_only=True)
    product_count = serializers.SerializerMethodField()

    class Meta:
        model = SellerProfile
        fields = ("store_name", "slug", "description", "logo_url", "city", "state",
                  "member_since", "product_count")

    def get_product_count(self, obj):
        return Product.objects.public().filter(seller=obj.user).count()


# ---------------------------------------------------------------- Admin panel
class AdminStoreSerializer(StoreReadMixin, serializers.ModelSerializer):
    """Staff and Admin see everything except the secrets, which are masked."""

    seller_name = serializers.CharField(source="user.full_name", read_only=True)
    seller_email = serializers.CharField(source="user.email", read_only=True)
    pan_masked = serializers.CharField(read_only=True)
    bank_account_masked = serializers.CharField(read_only=True)
    is_complete = serializers.BooleanField(read_only=True)
    payout_ready = serializers.BooleanField(read_only=True)

    class Meta:
        model = SellerProfile
        fields = (
            "seller_name", "seller_email", "store_name", "slug", "description", "logo_url",
            "support_phone", "address_line1", "address_line2", "city", "state", "pincode",
            "pan_masked", "gst_number", "bank_account_holder", "bank_name",
            "bank_account_masked", "bank_ifsc", "commission_percent",
            "is_complete", "payout_ready", "created_at", "updated_at",
        )
        read_only_fields = fields


class AdminCommissionSerializer(serializers.Serializer):
    commission_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=50)
