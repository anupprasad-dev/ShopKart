from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.products.models import Product


class Cart(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart of {self.user_id}"


class CartItem(models.Model):
    """
    Only the product and quantity are stored. The price is always read live from the product,
    so a cart can never hold an old price. (Orders will snapshot the price at checkout.)
    """

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.PositiveSmallIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-added_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "product"], name="unique_product_per_cart"),
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="cart_quantity_at_least_1"),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product_id}"


# ====================================================================== Orders
class ShipmentStatus(models.TextChoices):
    PLACED = "placed", "Placed"
    CONFIRMED = "confirmed", "Confirmed"
    PACKED = "packed", "Packed"
    SHIPPED = "shipped", "Shipped"
    OUT_FOR_DELIVERY = "out_for_delivery", "Out for delivery"
    DELIVERED = "delivered", "Delivered"
    CANCELLED = "cancelled", "Cancelled"


class Order(models.Model):
    """
    What the customer sees: one checkout. Items from different sellers are split into one
    Shipment per seller (see below), because each seller packs and ships on their own.

    The delivery address is COPIED here, so editing or deleting a saved address later
    never changes an old order.
    """

    number = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    payment_method = models.CharField(max_length=10, default="cod", editable=False)

    ship_full_name = models.CharField(max_length=100)
    ship_phone = models.CharField(max_length=10)
    ship_line1 = models.CharField(max_length=200)
    ship_line2 = models.CharField(max_length=200, blank=True)
    ship_landmark = models.CharField(max_length=100, blank=True)
    ship_city = models.CharField(max_length=80)
    ship_state = models.CharField(max_length=60)
    ship_pincode = models.CharField(max_length=6)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total=models.F("subtotal") + models.F("delivery_charge")),
                name="order_total_is_subtotal_plus_delivery",
            ),
        ]

    def __str__(self):
        return self.number

    @property
    def status(self):
        statuses = {s.status for s in self.shipments.all()}
        if statuses == {ShipmentStatus.CANCELLED}:
            return "cancelled"
        if statuses <= {ShipmentStatus.CANCELLED, ShipmentStatus.DELIVERED}:
            return "delivered"
        return "processing"

    @property
    def payable_amount(self):
        """What the customer still has to pay in cash. Cancelled shipments are not charged."""
        live = [s for s in self.shipments.all() if s.status != ShipmentStatus.CANCELLED]
        if not live:
            return Decimal("0.00")
        return sum((s.subtotal for s in live), Decimal("0.00")) + self.delivery_charge


class Shipment(models.Model):
    """The part of an order that one seller packs and ships. Holds the commission split."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="shipments")
    number = models.CharField(max_length=24, unique=True, editable=False)
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="shipments")
    status = models.CharField(max_length=20, choices=ShipmentStatus.choices, default=ShipmentStatus.PLACED, db_index=True)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2)
    seller_amount = models.DecimalField(max_digits=12, decimal_places=2)

    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    packed_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancelled_by_role = models.CharField(max_length=20, blank=True)

    # Delivery (Step 7)
    delivery_partner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="deliveries"
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    out_for_delivery_at = models.DateTimeField(null=True, blank=True)
    otp_nonce = models.CharField(max_length=32, blank=True, editable=False)  # the delivery code is derived from this
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    cash_collected = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    partner_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(subtotal=models.F("commission_amount") + models.F("seller_amount")),
                name="shipment_subtotal_is_commission_plus_seller_amount",
            ),
        ]

    def __str__(self):
        return self.number

    @property
    def cod_amount(self):
        """
        Cash the delivery partner collects for this package: its items, plus the order's delivery
        charge if this is the first package of the order that is still alive (so it is charged once).
        """
        first_live = self.order.shipments.exclude(status=ShipmentStatus.CANCELLED).order_by("id").values_list("id", flat=True).first()
        extra = self.order.delivery_charge if first_live == self.id else Decimal("0.00")
        return self.subtotal + extra


class ShipmentEvent(models.Model):
    """One line of the tracking history that the customer sees ("Packed", "Out for delivery", ...)."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20)
    message = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.shipment_id}: {self.message}"


class OrderItem(models.Model):
    """A product line, frozen at the moment of purchase (name, image and price are copied)."""

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL, related_name="order_items")
    product_name = models.CharField(max_length=200)
    image = models.URLField(max_length=500, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=1), name="order_item_quantity_at_least_1"),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"


# ====================================================================== Money settlement (Step 8)
class CashDeposit(models.Model):
    """Cash a delivery partner handed over to ShopKart. Recorded by Staff or Admin."""

    partner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cash_deposits")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="cash_deposit_positive")]

    def __str__(self):
        return f"{self.amount} from {self.partner_id}"


class SellerPayout(models.Model):
    """Money ShopKart paid to a seller's bank account. Recorded by an Admin, with the bank reference."""

    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payouts")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reference = models.CharField(max_length=50)  # bank transfer reference (UTR)
    note = models.CharField(max_length=200, blank=True)
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="seller_payout_positive")]

    def __str__(self):
        return f"{self.amount} to {self.seller_id}"
