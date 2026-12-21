"""
How orders are shown to each role.

  Customer      - their own orders, with the full delivery address.
  Seller        - only their own shipments. They see the customer's NAME and city/state/pincode,
                  but never the phone number or street address (privacy).
  Staff / Admin - everything.
"""
from rest_framework import serializers

from apps.users.models import Role

from .models import Order, OrderItem, Shipment, ShipmentStatus
from .services import CANCEL_ANY_TIME, CANCEL_EARLY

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

    TIMES = ["created_at", "confirmed_at", "packed_at", "shipped_at", "delivered_at", "cancelled_at"]


class CustomerShipmentSerializer(ShipmentBase):
    store = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Shipment
        fields = [
            "number", "status", "status_label", "store", "subtotal", "items", "can_cancel",
            "cancel_reason", "cancelled_by_role", *ShipmentBase.TIMES,
        ]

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

    class Meta:
        model = Shipment
        fields = [
            "number", "order_number", "status", "status_label", "customer", "subtotal",
            "commission_percent", "commission_amount", "seller_amount", "items",
            "can_confirm", "can_pack", "can_cancel", "cancel_reason", "cancelled_by_role", *ShipmentBase.TIMES,
        ]

    def get_customer(self, obj):
        o = obj.order  # the seller sees only what is needed to know where it is going
        return {"name": o.ship_full_name, "city": o.ship_city, "state": o.ship_state, "pincode": o.ship_pincode}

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

    class Meta:
        model = Shipment
        fields = [
            "number", "order_number", "order_total", "status", "status_label", "customer", "address", "seller",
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
