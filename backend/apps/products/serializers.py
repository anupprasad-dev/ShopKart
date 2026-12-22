from django.conf import settings
from rest_framework import serializers

from .models import Category, Product, ProductImage
from .utils import LARGE, THUMB, cloudinary_variant

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def check_image_upload(file):
    """Shared rules for every uploaded image: size limit and real file format."""
    max_mb = settings.MAX_IMAGE_SIZE_MB
    if file.size > max_mb * 1024 * 1024:
        raise serializers.ValidationError(f"Image must be smaller than {max_mb} MB.")
    # DRF has already opened the file with Pillow, so this is the real format, not the file name
    fmt = getattr(getattr(file, "image", None), "format", None)
    if fmt not in ALLOWED_IMAGE_FORMATS:
        raise serializers.ValidationError("Only JPEG, PNG or WEBP images are allowed.")
    return file


# ---------------------------------------------------------------- Categories
class CategorySerializer(serializers.ModelSerializer):
    image = serializers.ImageField(write_only=True, required=False)
    image_url = serializers.SerializerMethodField()
    parent = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(parent__isnull=True), required=False, allow_null=True
    )

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent", "image", "image_url", "is_active")
        read_only_fields = ("id", "slug")
        validators = []  # DRF's automatic unique-together check makes "parent" required, so we check by hand

    def validate(self, attrs):
        name = attrs.get("name", getattr(self.instance, "name", ""))
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        siblings = Category.objects.filter(name__iexact=name.strip(), parent=parent)
        if self.instance:
            siblings = siblings.exclude(pk=self.instance.pk)
        if siblings.exists():
            raise serializers.ValidationError({"name": "This category already exists here."})
        if self.instance and parent:
            if parent.pk == self.instance.pk:
                raise serializers.ValidationError({"parent": "A category cannot be its own parent."})
            if self.instance.children.exists():
                raise serializers.ValidationError(
                    {"parent": "A category that has sub categories cannot become a sub category."}
                )
        return attrs

    def validate_image(self, file):
        return check_image_upload(file)

    def get_image_url(self, obj):
        return cloudinary_variant(obj.image.url, THUMB) if obj.image else None


class AdminCategorySerializer(CategorySerializer):
    """Admin panel version: also shows how many products use the category."""

    product_count = serializers.IntegerField(read_only=True)

    class Meta(CategorySerializer.Meta):
        fields = CategorySerializer.Meta.fields + ("product_count",)


class CategoryMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


# ---------------------------------------------------------------- Images
class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    thumb = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ("id", "url", "thumb", "alt", "is_primary", "position")

    def get_url(self, obj):
        return cloudinary_variant(obj.image.url, LARGE)

    def get_thumb(self, obj):
        return cloudinary_variant(obj.image.url, THUMB)


class ProductImageUploadSerializer(serializers.Serializer):
    image = serializers.ImageField()
    alt = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_image(self, file):
        return check_image_upload(file)


class ProductImageUpdateSerializer(serializers.Serializer):
    alt = serializers.CharField(max_length=150, required=False, allow_blank=True)
    position = serializers.IntegerField(min_value=0, max_value=50, required=False)
    is_primary = serializers.BooleanField(required=False)


# ---------------------------------------------------------------- Public products
class ProductListSerializer(serializers.ModelSerializer):
    category = CategoryMiniSerializer(read_only=True)
    image = serializers.SerializerMethodField()
    store = serializers.SerializerMethodField()
    discount_percent = serializers.IntegerField(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "brand", "price", "mrp", "discount_percent",
                  "in_stock", "category", "image", "store", "rating_average", "rating_count")

    def get_store(self, obj):
        """Name and slug of the store that sells this product (never the seller's personal details)."""
        store = getattr(obj.seller, "store", None)  # also None if the seller has no store yet
        if store and store.is_complete:
            return {"name": store.store_name, "slug": store.slug}
        return None

    def get_image(self, obj):
        images = list(obj.images.all())  # prefetched, primary image comes first
        return cloudinary_variant(images[0].image.url, THUMB) if images else None


class ProductDetailSerializer(ProductListSerializer):
    images = ProductImageSerializer(many=True, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ("description", "stock", "images", "created_at")


# ---------------------------------------------------------------- Seller products
class SellerProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category_detail = CategoryMiniSerializer(source="category", read_only=True)

    # Changing any of these on a live product sends it back for review
    REVIEW_FIELDS = ("name", "description", "brand", "category")

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "description", "brand", "category", "category_detail",
                  "price", "mrp", "stock", "is_active", "status", "rejection_reason",
                  "images", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "status", "rejection_reason", "created_at", "updated_at")

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Name must be at least 3 characters.")
        return value

    def validate_category(self, value):
        if not value.is_active:
            raise serializers.ValidationError("This category is not available.")
        return value

    def validate(self, attrs):
        price = attrs.get("price", getattr(self.instance, "price", None))
        mrp = attrs.get("mrp", getattr(self.instance, "mrp", None))
        if price is not None and mrp is not None and price > mrp:
            raise serializers.ValidationError({"price": "Selling price cannot be higher than MRP."})
        return attrs

    def update(self, instance, validated_data):
        changed = any(
            f in validated_data and getattr(instance, f) != validated_data[f]
            for f in self.REVIEW_FIELDS
        )
        if changed and instance.status in (Product.Status.APPROVED, Product.Status.REJECTED):
            validated_data["status"] = Product.Status.PENDING
            validated_data["rejection_reason"] = ""
        return super().update(instance, validated_data)


# ---------------------------------------------------------------- Staff review
class StaffProductSerializer(SellerProductSerializer):
    seller_name = serializers.CharField(source="seller.full_name", read_only=True)
    seller_email = serializers.CharField(source="seller.email", read_only=True)

    class Meta(SellerProductSerializer.Meta):
        fields = SellerProductSerializer.Meta.fields + ("seller_name", "seller_email", "reviewed_at")
        read_only_fields = fields  # staff can only review, not edit


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500)
