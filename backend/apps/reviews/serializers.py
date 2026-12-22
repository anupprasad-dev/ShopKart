import re

from rest_framework import serializers

from .models import Review

CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value):
    """Trims the text and removes invisible control characters (new lines are kept)."""
    return CONTROL.sub("", value or "").strip()


def display_name(user):
    """'Anup Prasad' -> 'Anup P.'  Reviews never show an email or a full name."""
    parts = (user.full_name or "").split()
    if not parts:
        return "ShopKart customer"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


class ReviewWriteSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")

    def validate_title(self, value):
        return clean_text(value)

    def validate_comment(self, value):
        return clean_text(value)


class ReplySerializer(serializers.Serializer):
    reply = serializers.CharField(max_length=500)

    def validate_reply(self, value):
        value = clean_text(value)
        if not value:
            raise serializers.ValidationError("Write your reply.")
        return value


class HideSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)

    def validate_reason(self, value):
        value = clean_text(value)
        if not value:
            raise serializers.ValidationError("Please give a reason.")
        return value


class ReviewSerializer(serializers.ModelSerializer):
    """What everyone can see."""

    reviewer = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "rating", "title", "comment", "reviewer", "created_at", "updated_at", "seller_reply", "seller_replied_at"]

    def get_reviewer(self, obj):
        return display_name(obj.customer)


class MyReviewSerializer(ReviewSerializer):
    """The customer's own review. Also tells them if it was hidden."""

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ["is_visible", "hidden_reason"]


class SellerReviewSerializer(ReviewSerializer):
    product = serializers.SerializerMethodField()

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ["product"]

    def get_product(self, obj):
        return {"id": obj.product_id, "name": obj.product.name, "slug": obj.product.slug}


class AdminReviewSerializer(SellerReviewSerializer):
    customer = serializers.SerializerMethodField()
    store = serializers.SerializerMethodField()

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + [
            "product", "customer", "store", "is_visible", "hidden_reason", "hidden_at",
        ]

    def get_customer(self, obj):
        return {"id": obj.customer_id, "name": obj.customer.full_name, "email": obj.customer.email}

    def get_store(self, obj):
        store = getattr(obj.product.seller, "store", None)
        return store.store_name if store else None
