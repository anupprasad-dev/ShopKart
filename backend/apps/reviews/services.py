from decimal import Decimal

from django.db.models import Avg, Count

from apps.orders.models import OrderItem, ShipmentStatus
from apps.products.models import Product

from .models import Review


def has_purchased(user, product):
    """True only if this customer has a DELIVERED order containing the product."""
    return OrderItem.objects.filter(
        product=product, shipment__status=ShipmentStatus.DELIVERED, shipment__order__customer=user
    ).exists()


def summary_for(product_id):
    """Average, count and 1 to 5 star breakdown of the visible reviews of a product."""
    visible = Review.objects.filter(product_id=product_id, is_visible=True)
    stats = visible.aggregate(avg=Avg("rating"), n=Count("id"))
    counts = dict(visible.values_list("rating").annotate(n=Count("id")))
    average = Decimal(str(stats["avg"] or 0)).quantize(Decimal("0.01"))
    return {
        "average": average,
        "count": stats["n"],
        "breakdown": {str(star): counts.get(star, 0) for star in (5, 4, 3, 2, 1)},
    }


def refresh_rating(product_id):
    """Saves the average on the product, so lists can show and sort by it without extra queries."""
    s = summary_for(product_id)
    Product.objects.filter(pk=product_id).update(rating_average=s["average"], rating_count=s["count"])
    return s
