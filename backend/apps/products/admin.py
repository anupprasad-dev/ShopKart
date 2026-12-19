from django.contrib import admin
from django.utils import timezone

from .models import Category, Product, ProductImage


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "slug", "is_active")
    list_filter = ("is_active", "parent")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "category", "price", "mrp", "stock", "status", "is_active", "created_at")
    list_filter = ("status", "is_active", "category")
    search_fields = ("name", "brand", "seller__email")
    readonly_fields = ("slug", "reviewed_by", "reviewed_at", "created_at", "updated_at")
    inlines = [ProductImageInline]
    actions = ["approve_products"]

    @admin.action(description="Approve selected products (only those with images)")
    def approve_products(self, request, queryset):
        queryset = queryset.filter(images__isnull=False).distinct()
        queryset.update(
            status=Product.Status.APPROVED, rejection_reason="",
            reviewed_by=request.user, reviewed_at=timezone.now(),
        )
