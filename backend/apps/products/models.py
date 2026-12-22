import logging
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .utils import unique_slug

logger = logging.getLogger(__name__)


class Category(models.Model):
    """Two levels at most: a main category (e.g. Electronics) and its sub categories (e.g. Mobiles)."""

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="children"
    )
    image = models.ImageField(upload_to="shopkart/categories/", blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["parent", "name"], name="unique_category_name_per_parent")
        ]

    def clean(self):
        if self.parent_id and self.parent.parent_id:
            raise ValidationError("Categories can only be two levels deep.")
        if self.parent_id and self.parent_id == self.pk:
            raise ValidationError("A category cannot be its own parent.")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self.pk, 120)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent_id else self.name


class ProductQuerySet(models.QuerySet):
    def public(self):
        """Products that customers are allowed to see."""
        return self.filter(
            status="approved",
            is_active=True,
            seller__is_active=True,
            seller__is_approved=True,
        )


class Product(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="products"
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField()
    brand = models.CharField(max_length=100, blank=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Selling price.",
    )
    mrp = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Maximum retail price (the original price before discount).",
    )
    stock = models.PositiveIntegerField(default=0)
    # Kept up to date from the visible reviews (see apps/reviews/services.py)
    rating_average = models.DecimalField(max_digits=3, decimal_places=2, default=0, editable=False)
    rating_count = models.PositiveIntegerField(default=0, editable=False)
    # Seller controlled switch (hide/show a product without deleting it)
    is_active = models.BooleanField(default=True)
    # Staff controlled review status
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    rejection_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "is_active"]),
            models.Index(fields=["category", "status"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__lte=models.F("mrp")), name="price_lte_mrp"),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Product, self.name, self.pk, 220)
        super().save(*args, **kwargs)

    @property
    def is_public(self):
        """Same rule as Product.objects.public(), for a product already loaded in memory."""
        return (
            self.status == self.Status.APPROVED
            and self.is_active
            and self.seller.is_active
            and self.seller.is_approved
        )

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def discount_percent(self):
        if self.mrp and self.mrp > self.price:
            return int(round((self.mrp - self.price) / self.mrp * 100))
        return 0

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="shopkart/products/")
    alt = models.CharField(max_length=150, blank=True)
    is_primary = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "position", "id"]

    def __str__(self):
        return f"Image {self.pk} of {self.product_id}"


@receiver(post_delete, sender=ProductImage)
def delete_image_file(sender, instance, **kwargs):
    """Removes the file from Cloudinary when the image row is deleted."""
    try:
        if instance.image:
            instance.image.delete(save=False)
    except Exception:  # never block a database delete because of storage problems
        logger.exception("Could not delete image file %s", instance.image.name)


class WishlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlisted")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_wishlist_item"),
        ]

    def __str__(self):
        return f"{self.user_id} likes {self.product_id}"
