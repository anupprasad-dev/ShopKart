from decimal import Decimal

from django.conf import settings


def delivery_charge_for(subtotal):
    """Delivery is free once the items total reaches FREE_DELIVERY_ABOVE. An empty cart pays nothing."""
    subtotal = Decimal(subtotal)
    if subtotal <= 0 or subtotal >= Decimal(settings.FREE_DELIVERY_ABOVE):
        return Decimal("0.00")
    return Decimal(settings.DELIVERY_CHARGE).quantize(Decimal("0.01"))
