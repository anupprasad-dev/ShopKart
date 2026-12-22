"""
The business rules of orders. Views only call these functions.

Everything that changes stock or money runs inside one database transaction, with the
affected rows locked, so two people buying the last item at the same time cannot both succeed.
"""
import hashlib
import hmac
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

from .models import Cart, Order, OrderItem, Shipment, ShipmentEvent, ShipmentStatus
from .pricing import delivery_charge_for
from .serializers import get_cart, item_issue

S = ShipmentStatus

# Customers and sellers may cancel until the seller has packed the parcel.
# Staff and Admin may also cancel a packed parcel.
CANCEL_EARLY = (S.PLACED, S.CONFIRMED)
CANCEL_ANY_TIME = (S.PLACED, S.CONFIRMED, S.PACKED)


def log_event(shipment, status, message):
    ShipmentEvent.objects.create(shipment=shipment, status=status, message=message)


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
            log_event(shipment, "placed", "Order placed")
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
        log_event(shipment, new_status, "Seller confirmed your order" if new_status == S.CONFIRMED else "Packed and ready for pickup")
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
        who = {Role.CUSTOMER: "you", Role.SELLER: "the seller"}.get(actor.role, "ShopKart support")
        log_event(shipment, "cancelled", f"Cancelled by {who}")
    return shipment


# ====================================================================== Delivery (Step 7)
def delivery_otp(shipment):
    """
    The 6 digit code the customer tells the delivery partner at the door.
    It is calculated from the server's secret key and a random value stored on the package, so
    nothing guessable is stored, and the partner can never see it in any API.
    """
    if not shipment.otp_nonce:
        return None
    digest = hmac.new(settings.SECRET_KEY.encode(), f"{shipment.number}:{shipment.otp_nonce}".encode(), hashlib.sha256).hexdigest()
    return f"{int(digest, 16) % 10 ** 6:06d}"


def _own_shipment(partner, number):
    """Locks one package that belongs to this partner."""
    shipment = (
        Shipment.objects.select_for_update(of=("self",)).filter(number=number, delivery_partner=partner).first()
    )
    if shipment is None:
        raise Shipment.DoesNotExist
    return shipment


def claim_shipment(partner, number):
    """A partner takes a packed parcel. First come, first served."""
    from apps.users.models import User

    with transaction.atomic():
        User.objects.select_for_update().get(pk=partner.pk)  # one claim per partner at a time, so the limit is exact
        active = Shipment.objects.filter(
            delivery_partner=partner, status__in=[S.PACKED, S.SHIPPED, S.OUT_FOR_DELIVERY]
        ).count()
        if active >= settings.MAX_ACTIVE_DELIVERIES:
            raise BadRequest(f"You already hold {active} parcels. Deliver some before taking more.")
        shipment = Shipment.objects.select_for_update(of=("self",)).filter(number=number).first()
        if shipment is None or shipment.status != S.PACKED or shipment.delivery_partner_id:
            raise BadRequest("This parcel is no longer available.")
        shipment.delivery_partner = partner
        shipment.assigned_at = timezone.now()
        shipment.save(update_fields=["delivery_partner", "assigned_at"])
        log_event(shipment, "assigned", "Delivery partner assigned")
    return shipment


def release_shipment(partner, number):
    """Gives a parcel back (only before it is picked up)."""
    with transaction.atomic():
        try:
            shipment = _own_shipment(partner, number)
        except Shipment.DoesNotExist:
            raise BadRequest("This parcel is not assigned to you.")
        if shipment.status != S.PACKED:
            raise BadRequest("You can only give back a parcel before picking it up.")
        shipment.delivery_partner = None
        shipment.assigned_at = None
        shipment.save(update_fields=["delivery_partner", "assigned_at"])
        log_event(shipment, "released", "Waiting for a new delivery partner")
    return shipment


def _move(partner, number, from_status, to_status, stamp, message):
    with transaction.atomic():
        try:
            shipment = _own_shipment(partner, number)
        except Shipment.DoesNotExist:
            raise BadRequest("This parcel is not assigned to you.")
        if shipment.status != from_status:
            raise BadRequest(f"This parcel is {shipment.get_status_display().lower()}, so this step is not possible now.")
        shipment.status = to_status
        setattr(shipment, stamp, timezone.now())
        fields = ["status", stamp]
        if to_status == S.OUT_FOR_DELIVERY:
            shipment.otp_nonce = secrets.token_hex(8)
            shipment.otp_attempts = 0
            fields += ["otp_nonce", "otp_attempts"]
        shipment.save(update_fields=fields)
        log_event(shipment, to_status, message)
    return shipment


def pickup_shipment(partner, number):
    return _move(partner, number, S.PACKED, S.SHIPPED, "shipped_at", "Picked up from the seller")


def start_delivery(partner, number):
    return _move(partner, number, S.SHIPPED, S.OUT_FOR_DELIVERY, "out_for_delivery_at", "Out for delivery")


def complete_delivery(partner, number, otp):
    """The partner enters the code the customer tells them. Wrong codes are counted and eventually lock the parcel."""
    wrong = False
    with transaction.atomic():
        try:
            shipment = _own_shipment(partner, number)
        except Shipment.DoesNotExist:
            raise BadRequest("This parcel is not assigned to you.")
        if shipment.status != S.OUT_FOR_DELIVERY:
            raise BadRequest("This parcel is not out for delivery.")
        if shipment.otp_attempts >= settings.DELIVERY_OTP_MAX_ATTEMPTS:
            raise BadRequest("Too many wrong codes. Please contact ShopKart support to unlock this parcel.")
        if not hmac.compare_digest(str(otp), delivery_otp(shipment)):
            shipment.otp_attempts += 1
            shipment.save(update_fields=["otp_attempts"])
            wrong = True
        else:
            shipment.cash_collected = shipment.cod_amount
            shipment.partner_fee = Decimal(settings.DELIVERY_PARTNER_FEE)
            shipment.status = S.DELIVERED
            shipment.delivered_at = timezone.now()
            shipment.save(update_fields=["cash_collected", "partner_fee", "status", "delivered_at"])
            log_event(shipment, "delivered", "Delivered")
    if wrong:  # raised outside the transaction so the attempt count is kept
        left = settings.DELIVERY_OTP_MAX_ATTEMPTS - shipment.otp_attempts
        raise BadRequest(f"Wrong code. {left} attempt(s) left." if left else "Too many wrong codes. Please contact ShopKart support to unlock this parcel.")
    return shipment


def reset_delivery_otp(number):
    """Support gives the customer a fresh code and unlocks the parcel."""
    with transaction.atomic():
        shipment = Shipment.objects.select_for_update(of=("self",)).filter(number=number).first()
        if shipment is None:
            raise Shipment.DoesNotExist
        if shipment.status != S.OUT_FOR_DELIVERY:
            raise BadRequest("Only a parcel that is out for delivery has a delivery code.")
        shipment.otp_nonce = secrets.token_hex(8)
        shipment.otp_attempts = 0
        shipment.save(update_fields=["otp_nonce", "otp_attempts"])
        log_event(shipment, "otp_reset", "A new delivery code was issued")
    return shipment
