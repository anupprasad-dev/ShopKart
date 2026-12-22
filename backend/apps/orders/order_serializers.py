"""
How orders are shown to each role.

  Customer      - their own orders, with the full delivery address.
  Seller        - only their own shipments. They see the customer's NAME and city/state/pincode,
                  but never the phone number or street address (privacy).
  Staff / Admin - everything.
"""
from django.conf import settings
from rest_framework import serializers

from apps.users.models import Role

from .models import Order, OrderItem, Shipment, ShipmentStatus
from .models import ShipmentEvent
from .services import CANCEL_ANY_TIME, CANCEL_EARLY, delivery_otp

S = ShipmentStatus


class OrderItemSerializer(serializers.ModelSerializer):
    product_slug = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "product_slug", "image", "price", "mrp", "quantity", "line_total"]

    def get_product_slug(self, obj):
        return obj.product.slug if obj.product_id else None


def store_of(user):
    store = getattr(user, "store", None)
    return {"name": store.store_name, "slug": store.slug} if store else None


class ShipmentBase(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    TIMES = ["created_at", "confirmed_at", "packed_at", "shipped_at", "out_for_delivery_at", "delivered_at", "cancelled_at"]


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShipmentEvent
        fields = ["status", "message", "created_at"]


class CustomerShipmentSerializer(ShipmentBase):
    store = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    events = EventSerializer(many=True, read_only=True)
    delivery_otp = serializers.SerializerMethodField()
    delivery_partner = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "number", "status", "status_label", "store", "subtotal", "items", "can_cancel",
            "cancel_reason", "cancelled_by_role", "events", "delivery_otp", "delivery_partner", "cod_amount",
            *ShipmentBase.TIMES,
        ]

    cod_amount = serializers.SerializerMethodField()

    def get_cod_amount(self, obj):
        return obj.cod_amount

    def get_delivery_otp(self, obj):
        # Only while the parcel is on its way to the door. The customer tells it to the delivery partner.
        return delivery_otp(obj) if obj.status == S.OUT_FOR_DELIVERY else None

    def get_delivery_partner(self, obj):
        if obj.status != S.OUT_FOR_DELIVERY or not obj.delivery_partner_id:
            return None
        partner = obj.delivery_partner
        return {"name": partner.full_name.split(" ")[0], "phone": partner.phone}

    def get_store(self, obj):
        return store_of(obj.seller)

    def get_can_cancel(self, obj):
        return obj.status in CANCEL_EARLY


def address_block(order):
    return {
        "full_name": order.ship_full_name,
        "phone": order.ship_phone,
        "line1": order.ship_line1,
        "line2": order.ship_line2,
        "landmark": order.ship_landmark,
        "city": order.ship_city,
        "state": order.ship_state,
        "pincode": order.ship_pincode,
    }


class OrderSerializer(serializers.ModelSerializer):
    """A customer's order. The queryset must prefetch shipments__items and shipments__seller__store."""

    status = serializers.CharField(read_only=True)
    payable_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    address = serializers.SerializerMethodField()
    shipments = CustomerShipmentSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "number", "status", "payment_method", "created_at", "subtotal", "delivery_charge", "total",
            "payable_amount", "address", "shipments", "item_count",
        ]

    def get_address(self, obj):
        return address_block(obj)

    def get_item_count(self, obj):
        return sum(i.quantity for s in obj.shipments.all() for i in s.items.all())


class SellerShipmentSerializer(ShipmentBase):
    order_number = serializers.CharField(source="order.number", read_only=True)
    customer = serializers.SerializerMethodField()
    can_confirm = serializers.SerializerMethodField()
    can_pack = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    delivery_partner = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "number", "order_number", "status", "status_label", "customer", "delivery_partner", "subtotal",
            "commission_percent", "commission_amount", "seller_amount", "items",
            "can_confirm", "can_pack", "can_cancel", "cancel_reason", "cancelled_by_role", *ShipmentBase.TIMES,
        ]

    def get_customer(self, obj):
        o = obj.order  # the seller sees only what is needed to know where it is going
        return {"name": o.ship_full_name, "city": o.ship_city, "state": o.ship_state, "pincode": o.ship_pincode}

    def get_delivery_partner(self, obj):
        return obj.delivery_partner.full_name.split(" ")[0] if obj.delivery_partner_id else None

    def get_can_confirm(self, obj):
        return obj.status == S.PLACED

    def get_can_pack(self, obj):
        return obj.status == S.CONFIRMED

    def get_can_cancel(self, obj):
        return obj.status in CANCEL_EARLY


class AdminShipmentSerializer(ShipmentBase):
    order_number = serializers.CharField(source="order.number", read_only=True)
    order_total = serializers.DecimalField(source="order.total", max_digits=12, decimal_places=2, read_only=True)
    customer = serializers.SerializerMethodField()
    address = serializers.SerializerMethodField()
    seller = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()
    can_reset_otp = serializers.SerializerMethodField()
    delivery_partner = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "number", "order_number", "order_total", "status", "status_label", "customer", "address", "seller",
            "delivery_partner", "otp_attempts", "can_reset_otp", "cash_collected",
            "subtotal", "commission_percent", "commission_amount", "seller_amount", "items", "can_cancel",
            "cancel_reason", "cancelled_by_role", *ShipmentBase.TIMES,
        ]

    def get_customer(self, obj):
        c = obj.order.customer
        return {"id": c.id, "name": c.full_name, "email": c.email}

    def get_address(self, obj):
        return address_block(obj.order)

    def get_seller(self, obj):
        return {"id": obj.seller_id, "email": obj.seller.email, "store": store_of(obj.seller)}

    def get_can_cancel(self, obj):
        return obj.status in CANCEL_ANY_TIME

    def get_can_reset_otp(self, obj):
        return obj.status == S.OUT_FOR_DELIVERY

    def get_delivery_partner(self, obj):
        d = obj.delivery_partner
        return {"id": d.id, "name": d.full_name, "email": d.email, "phone": d.phone} if d else None


# ---------------------------------------------------------------- Delivery partner
class DeliveryAvailableSerializer(serializers.ModelSerializer):
    """A parcel waiting for a partner. Nothing private yet: only cities, so the partner can choose."""

    items = OrderItemSerializer(many=True, read_only=True)
    store = serializers.SerializerMethodField()
    drop = serializers.SerializerMethodField()
    cod_amount = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = ["number", "store", "drop", "items", "cod_amount", "packed_at"]

    def get_store(self, obj):
        s = getattr(obj.seller, "store", None)
        return {"name": s.store_name, "city": s.city, "state": s.state, "pincode": s.pincode} if s else None

    def get_drop(self, obj):
        o = obj.order
        return {"city": o.ship_city, "state": o.ship_state, "pincode": o.ship_pincode}

    def get_cod_amount(self, obj):
        return obj.cod_amount


class DeliveryMineSerializer(DeliveryAvailableSerializer):
    """
    A parcel this partner holds. Pickup details are shown from the moment they take it.
    The customer's name, phone and street address appear only between pickup and delivery.
    """

    status_label = serializers.CharField(source="get_status_display", read_only=True)
    pickup = serializers.SerializerMethodField()
    customer = serializers.SerializerMethodField()
    can_release = serializers.SerializerMethodField()
    can_pickup = serializers.SerializerMethodField()
    can_start = serializers.SerializerMethodField()
    can_deliver = serializers.SerializerMethodField()
    otp_locked = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "number", "status", "status_label", "store", "pickup", "drop", "customer", "items", "cod_amount",
            "cash_collected", "partner_fee", "assigned_at", "shipped_at", "out_for_delivery_at", "delivered_at",
            "can_release", "can_pickup", "can_start", "can_deliver", "otp_locked",
        ]

    def get_pickup(self, obj):
        if obj.status not in (S.PACKED, S.SHIPPED):
            return None
        s = getattr(obj.seller, "store", None)
        if not s:
            return None
        line = s.address_line1 + (f", {s.address_line2}" if s.address_line2 else "")
        return {"store": s.store_name, "phone": s.support_phone, "address": line, "city": s.city, "state": s.state, "pincode": s.pincode}

    def get_customer(self, obj):
        if obj.status not in (S.SHIPPED, S.OUT_FOR_DELIVERY):
            return None
        return address_block(obj.order)

    def get_can_release(self, obj):
        return obj.status == S.PACKED

    def get_can_pickup(self, obj):
        return obj.status == S.PACKED

    def get_can_start(self, obj):
        return obj.status == S.SHIPPED

    def get_can_deliver(self, obj):
        return obj.status == S.OUT_FOR_DELIVERY and not self.get_otp_locked(obj)

    def get_otp_locked(self, obj):
        return obj.status == S.OUT_FOR_DELIVERY and obj.otp_attempts >= settings.DELIVERY_OTP_MAX_ATTEMPTS
