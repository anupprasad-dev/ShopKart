from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from apps.products.utils import THUMB, cloudinary_variant

from .models import Cart
from .pricing import delivery_charge_for


class AddToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=99, default=1)


class QuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=99)


def get_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def item_issue(item):
    """Why this cart line cannot be bought right now, or None if it can."""
    product = item.product
    if not product.is_public:
        return "This product is no longer available."
    if product.stock < 1:
        return "Out of stock."
    if item.quantity > product.stock:
        return f"Only {product.stock} left in stock."
    return None


def serialize_cart(cart):
    """
    The whole cart as the frontend needs it. Prices are read live from the products.
    Totals only count lines that can actually be bought right now.
    """
    items = cart.items.select_related("product__category", "product__seller__store").prefetch_related(
        "product__images"
    )
    rows, subtotal, total_mrp, units, blocked = [], Decimal("0"), Decimal("0"), 0, 0
    for item in items:
        p = item.product
        issue = item_issue(item)
        line_total = p.price * item.quantity
        if issue is None:
            subtotal += line_total
            total_mrp += p.mrp * item.quantity
        else:
            blocked += 1
        units += item.quantity
        images = list(p.images.all())  # prefetched, primary image first
        store = getattr(p.seller, "store", None)
        rows.append({
            "id": item.id,
            "quantity": item.quantity,
            "line_total": line_total,
            "available": issue is None,
            "issue": issue,
            "product": {
                "id": p.id,
                "name": p.name,
                "slug": p.slug,
                "brand": p.brand,
                "price": p.price,
                "mrp": p.mrp,
                "stock": p.stock,
                "image": cloudinary_variant(images[0].image.url, THUMB) if images else None,
                "store": {"name": store.store_name, "slug": store.slug} if store and store.is_complete else None,
            },
        })
    return {
        "items": rows,
        "item_count": units,
        "unavailable_count": blocked,
        "subtotal": subtotal,
        "total_mrp": total_mrp,
        "discount": total_mrp - subtotal,
        "delivery_charge": delivery_charge_for(subtotal),
        "total": subtotal + delivery_charge_for(subtotal),
        "free_delivery_above": settings.FREE_DELIVERY_ABOVE,
        "cod_max_order_value": settings.COD_MAX_ORDER_VALUE,
    }
