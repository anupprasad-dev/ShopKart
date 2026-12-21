"""
The business rules of orders. Views only call these functions.

Everything that changes stock or money runs inside one database transaction, with the
affected rows locked, so two people buying the last item at the same time cannot both succeed.
"""
import secrets
from collections import defaultdict
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.products.models import Product
from apps.products.utils import THUMB, cloudinary_variant
from apps.sellers.commission import split_amount
from apps.sellers.models import default_commission
from apps.users.exceptions import BadRequest
from apps.users.models import Address, Role

from .models import Cart, Order, OrderItem, Shipment, ShipmentStatus
from .pricing import delivery_charge_for
from .serializers import get_cart, item_issue

S = ShipmentStatus

# Customers and sellers may cancel until the seller has packed the parcel.
# Staff and Admin may also cancel a packed parcel.
CANCEL_EARLY = (S.PLACED, S.CONFIRMED)
CANCEL_ANY_TIME = (S.PLACED, S.CONFIRMED, S.PACKED)


def _new_order_number():
    """Looks like SK261220483920. The random part makes numbers impossible to guess."""
    while True:
        number = f"SK{timezone.localdate():%y%m%d}{secrets.randbelow(10 ** 6):06d}"
        if not Order.objects.filter(number=number).exists():
            return number


def _first_image(product):
    image = product.images.first()
    return cloudinary_variant(image.image.url, THUMB) if image else ""


def place_order(user, address_id):
    """Turns the customer's cart into an order. Returns the new Order."""
    address = Address.objects.filter(pk=address_id, user=user).first()
    if address is None:
        raise BadRequest("Please choose one of your saved delivery addresses.")

    with transaction.atomic():
        cart = Cart.objects.select_for_update().get(pk=get_cart(user).pk)
        lines = list(cart.items.all())
        if not lines:
            raise BadRequest("Your cart is empty.")

        # Lock the products in a fixed order, so two checkouts can never wait on each other.
        locked = {
            p.pk: p
            for p in Product.objects.select_related("seller")
            .select_for_update(of=("self",))
            .filter(pk__in=[line.product_id for line in lines])
            .order_by("pk")
        }

        issues = []
        for line in lines:
            line.product = locked[line.product_id]
            problem = item_issue(line)
            if problem:
                issues.append({"product": line.product.name, "message": problem})
        if issues:
            raise BadRequest({
                "detail": "Some items in your cart cannot be bought right now. Please review your cart.",
                "issues": issues,
            })

        by_seller = defaultdict(list)
        for line in lines:
            by_seller[line.product.seller_id].append(line)

        subtotal = sum((l.product.price * l.quantity for l in lines), Decimal("0.00"))
        delivery = delivery_charge_for(subtotal)
        total = subtotal + delivery
        if total > Decimal(settings.COD_MAX_ORDER_VALUE):
            raise BadRequest(
                f"Cash on delivery is available up to ₹{settings.COD_MAX_ORDER_VALUE} per order. "
                "Please remove some items."
            )

        order = Order.objects.create(
            number=_new_order_number(),
            customer=user,
            ship_full_name=address.full_name,
            ship_phone=address.phone,
            ship_line1=address.line1,
            ship_line2=address.line2,
            ship_landmark=address.landmark,
            ship_city=address.city,
            ship_state=address.state,
            ship_pincode=address.pincode,
            subtotal=subtotal,
            delivery_charge=delivery,
            total=total,
        )

        for index, seller_lines in enumerate(by_seller.values(), start=1):
            seller = seller_lines[0].product.seller
            store = getattr(seller, "store", None)
            percent = store.commission_percent if store else default_commission()
            shipment_subtotal = sum((l.product.price * l.quantity for l in seller_lines), Decimal("0.00"))
            commission, seller_amount = split_amount(shipment_subtotal, percent)
            shipment = Shipment.objects.create(
                order=order,
                number=f"{order.number}-{index}",
                seller=seller,
                subtotal=shipment_subtotal,
                commission_percent=percent,
                commission_amount=commission,
                seller_amount=seller_amount,
            )
            for line in seller_lines:
                product = line.product
                # Safe even without the lock above: the update only succeeds if enough stock is left.
                updated = Product.objects.filter(pk=product.pk, stock__gte=line.quantity).update(
                    stock=F("stock") - line.quantity
                )
                if not updated:
                    raise BadRequest(f"{product.name} just went out of stock.")
                OrderItem.objects.create(
                    shipment=shipment,
                    product=product,
                    product_name=product.name,
                    image=_first_image(product),
                    price=product.price,
                    mrp=product.mrp,
                    quantity=line.quantity,
                    line_total=product.price * line.quantity,
                )

        cart.items.all().delete()  # a second click finds an empty cart, so no double order
    return order


def _locked_shipment(shipment_id):
    return Shipment.objects.select_for_update(of=("self",)).get(pk=shipment_id)


def advance_shipment(shipment_id, new_status):
    """Seller moves a shipment forward: placed -> confirmed -> packed."""
    allowed_from = {S.CONFIRMED: S.PLACED, S.PACKED: S.CONFIRMED}
    stamp = {S.CONFIRMED: "confirmed_at", S.PACKED: "packed_at"}
    with transaction.atomic():
        shipment = _locked_shipment(shipment_id)
        if shipment.status != allowed_from[new_status]:
            raise BadRequest(f"This order is {shipment.get_status_display().lower()}, so it cannot be marked {new_status}.")
        shipment.status = new_status
        setattr(shipment, stamp[new_status], timezone.now())
        shipment.save(update_fields=["status", stamp[new_status]])
    return shipment


def cancel_shipment(shipment_id, actor, reason=""):
    """
    Cancels one shipment and puts its items back into stock.
    The caller must already have checked that this actor may see this shipment.
    """
    reason = (reason or "").strip()
    if actor.role != Role.CUSTOMER and not reason:
        raise BadRequest("Please give a reason for the cancellation.")
    with transaction.atomic():
        shipment = _locked_shipment(shipment_id)
        allowed = CANCEL_ANY_TIME if actor.role in (Role.STAFF, Role.ADMIN) else CANCEL_EARLY
        if shipment.status not in allowed:
            raise BadRequest(
                f"This order is {shipment.get_status_display().lower()} and can no longer be cancelled."
                if shipment.status != S.CANCELLED else "This order is already cancelled."
            )
        for item in shipment.items.order_by("product_id"):
            if item.product_id:
                Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
        shipment.status = S.CANCELLED
        shipment.cancelled_at = timezone.now()
        shipment.cancel_reason = reason[:200]
        shipment.cancelled_by = actor
        shipment.cancelled_by_role = actor.role
        shipment.save(update_fields=["status", "cancelled_at", "cancel_reason", "cancelled_by", "cancelled_by_role"])
    return shipment
