from django.conf import settings
from django.db import transaction
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.products.models import Product
from apps.users.exceptions import BadRequest
from apps.users.permissions import IsCustomer, IsDeliveryPartner, IsSeller, IsStaffRole

from . import finance, services
from .models import Cart, CartItem, Order, Shipment, ShipmentStatus
from .order_serializers import (
    AdminShipmentSerializer,
    DeliveryAvailableSerializer,
    DeliveryMineSerializer,
    OrderSerializer,
    SellerShipmentSerializer,
)
from .serializers import AddToCartSerializer, QuantitySerializer, get_cart, serialize_cart


def check_quantity(product, quantity):
    """Raises a clear message if this many of the product cannot be bought."""
    if quantity > settings.MAX_CART_QUANTITY:
        raise BadRequest(f"You can buy at most {settings.MAX_CART_QUANTITY} of one item.")
    if product.stock < 1:
        raise BadRequest("This product is out of stock.")
    if quantity > product.stock:
        raise BadRequest(f"Only {product.stock} left in stock.")


class CartView(APIView):
    """GET /api/cart/ shows the cart. DELETE /api/cart/ empties it."""

    permission_classes = [IsCustomer]

    def get(self, request):
        return Response(serialize_cart(get_cart(request.user)))

    def delete(self, request):
        cart = get_cart(request.user)
        cart.items.all().delete()
        return Response(serialize_cart(cart))


class CartItemCreateView(APIView):
    """POST /api/cart/items/  {"product_id": 5, "quantity": 2}  adds, or increases if already there."""

    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data["product_id"]
        quantity = serializer.validated_data["quantity"]

        with transaction.atomic():
            cart = Cart.objects.select_for_update().get(pk=get_cart(request.user).pk)  # one change at a time
            product = Product.objects.public().filter(pk=product_id).first()
            if product is None:
                raise BadRequest("This product is not available.")
            item = cart.items.filter(product=product).first()
            check_quantity(product, (item.quantity if item else 0) + quantity)
            if item is None:
                if cart.items.count() >= settings.MAX_CART_ITEMS:
                    raise BadRequest(f"Your cart can hold at most {settings.MAX_CART_ITEMS} different products.")
                CartItem.objects.create(cart=cart, product=product, quantity=quantity)
                code = status.HTTP_201_CREATED
            else:
                item.quantity += quantity
                item.save(update_fields=["quantity"])
                code = status.HTTP_200_OK
        return Response(serialize_cart(cart), status=code)


class CartItemDetailView(APIView):
    """PATCH /api/cart/items/<id>/ {"quantity": 3}    DELETE /api/cart/items/<id>/"""

    permission_classes = [IsCustomer]

    def _item(self, request, pk):
        # Only the customer's own cart lines can be reached. Anyone else's gives 404.
        return get_object_or_404(
            CartItem.objects.select_related("product__seller", "cart"), pk=pk, cart__user=request.user
        )

    def patch(self, request, pk):
        item = self._item(request, pk)
        serializer = QuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quantity = serializer.validated_data["quantity"]
        if quantity >= item.quantity:  # lowering the quantity is always allowed
            if not item.product.is_public:
                raise BadRequest("This product is no longer available.")
            check_quantity(item.product, quantity)
        item.quantity = quantity
        item.save(update_fields=["quantity"])
        return Response(serialize_cart(item.cart))

    def delete(self, request, pk):
        item = self._item(request, pk)
        cart = item.cart
        item.delete()
        return Response(serialize_cart(cart))


# ====================================================================== Orders: customer
class CheckoutThrottle(UserRateThrottle):
    """Only placing an order is limited. Viewing orders is not."""

    scope = "checkout"

    def allow_request(self, request, view):
        if request.method != "POST":
            return True
        return super().allow_request(request, view)


class PlaceOrderSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(min_value=1)


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


def order_queryset():
    return Order.objects.prefetch_related(
        "shipments__items__product", "shipments__seller__store", "shipments__events", "shipments__delivery_partner"
    )


class OrderListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/orders/   my orders, newest first
    POST /api/orders/   {"address_id": 3}  places a COD order from the cart
    """

    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer
    throttle_classes = [UserRateThrottle, CheckoutThrottle]

    def get_queryset(self):
        return order_queryset().filter(customer=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.place_order(request.user, serializer.validated_data["address_id"])
        order = order_queryset().get(pk=order.pk)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(generics.RetrieveAPIView):
    """GET /api/orders/<number>/  (404 for anyone else's order)"""

    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer
    lookup_field = "number"

    def get_queryset(self):
        return order_queryset().filter(customer=self.request.user)


class CustomerCancelView(APIView):
    """POST /api/orders/shipments/<shipment number>/cancel/  {"reason": "optional"}"""

    permission_classes = [IsCustomer]

    def post(self, request, number):
        shipment = get_object_or_404(Shipment, number=number, order__customer=request.user)
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.cancel_shipment(shipment.pk, request.user, serializer.validated_data["reason"])
        return Response(OrderSerializer(order_queryset().get(pk=shipment.order_id)).data)


# ====================================================================== Orders: seller
def seller_shipments(user):
    return Shipment.objects.filter(seller=user).select_related("order", "delivery_partner").prefetch_related("items")


class SellerOrderListView(generics.ListAPIView):
    """GET /api/seller/orders/?status=placed   the seller's own orders only"""

    permission_classes = [IsSeller]
    serializer_class = SellerShipmentSerializer
    filterset_fields = ["status"]
    search_fields = ["number", "order__ship_full_name"]
    ordering = ["-created_at", "-id"]
    ordering_fields = ["created_at", "subtotal"]

    def get_queryset(self):
        return seller_shipments(self.request.user)


class SellerOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [IsSeller]
    serializer_class = SellerShipmentSerializer
    lookup_field = "number"

    def get_queryset(self):
        return seller_shipments(self.request.user)


class SellerOrderActionView(APIView):
    """POST /api/seller/orders/<number>/confirm|pack|cancel/"""

    permission_classes = [IsSeller]
    action = None

    def post(self, request, number):
        shipment = get_object_or_404(Shipment, number=number, seller=request.user)
        if self.action == "cancel":
            serializer = CancelSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.cancel_shipment(shipment.pk, request.user, serializer.validated_data["reason"])
        elif self.action == "confirm":
            services.advance_shipment(shipment.pk, ShipmentStatus.CONFIRMED)
        else:
            services.advance_shipment(shipment.pk, ShipmentStatus.PACKED)
        return Response(SellerShipmentSerializer(seller_shipments(request.user).get(pk=shipment.pk)).data)


class SellerEarningsView(APIView):
    """
    GET /api/seller/earnings/
    earned  = delivered orders (money the seller is owed, after ShopKart's commission)
    pending = orders still on their way (not earned yet)
    """

    permission_classes = [IsSeller]

    def get(self, request):
        mine = Shipment.objects.filter(seller=request.user)

        def totals(queryset):
            row = queryset.aggregate(
                orders=Count("id"), sales=Sum("subtotal"), commission=Sum("commission_amount"), earnings=Sum("seller_amount")
            )
            return {k: (v or 0) for k, v in row.items()}

        S = ShipmentStatus
        money = finance.seller_money(request.user)
        return Response({
            "paid": money["paid"],
            "balance": money["balance"],  # earned and not yet paid out
            "earned": totals(mine.filter(status=S.DELIVERED)),
            "pending": totals(mine.exclude(status__in=[S.DELIVERED, S.CANCELLED])),
            "cancelled": {"orders": mine.filter(status=S.CANCELLED).count()},
        })


# ====================================================================== Orders: staff / admin
def admin_shipments():
    return Shipment.objects.select_related("order__customer", "seller__store", "delivery_partner").prefetch_related("items__product")


class AdminOrderListView(generics.ListAPIView):
    """GET /api/admin/orders/?status=&search=&page=   (one row per seller shipment)"""

    permission_classes = [IsStaffRole]
    serializer_class = AdminShipmentSerializer
    filterset_fields = ["status"]
    search_fields = ["number", "order__number", "order__customer__email", "seller__email", "order__ship_full_name"]
    ordering = ["-created_at", "-id"]
    ordering_fields = ["created_at", "subtotal"]

    def get_queryset(self):
        return admin_shipments()


class AdminOrderCancelView(APIView):
    """POST /api/admin/orders/<shipment number>/cancel/  {"reason": "required"}"""

    permission_classes = [IsStaffRole]

    def post(self, request, number):
        shipment = get_object_or_404(Shipment, number=number)
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.cancel_shipment(shipment.pk, request.user, serializer.validated_data["reason"])
        return Response(AdminShipmentSerializer(admin_shipments().get(pk=shipment.pk)).data)


class AdminOtpResetView(APIView):
    """POST /api/admin/orders/<number>/reset-otp/  gives the customer a fresh delivery code and unlocks the parcel."""

    permission_classes = [IsStaffRole]

    def post(self, request, number):
        shipment = get_object_or_404(Shipment, number=number)
        services.reset_delivery_otp(shipment.number)
        return Response(AdminShipmentSerializer(admin_shipments().get(pk=shipment.pk)).data)


# ====================================================================== Delivery partner
class OtpThrottle(UserRateThrottle):
    scope = "otp"


class DeliveryAvailableView(generics.ListAPIView):
    """GET /api/delivery/available/?search=<city or pincode>   packed parcels nobody has taken yet"""

    permission_classes = [IsDeliveryPartner]
    serializer_class = DeliveryAvailableSerializer
    search_fields = ["order__ship_city", "order__ship_pincode", "seller__store__city"]
    ordering = ["packed_at", "id"]

    def get_queryset(self):
        return (
            Shipment.objects.filter(status=ShipmentStatus.PACKED, delivery_partner__isnull=True)
            .select_related("order", "seller__store")
            .prefetch_related("items")
        )


def partner_shipments(user):
    return (
        Shipment.objects.filter(delivery_partner=user)
        .select_related("order", "seller__store")
        .prefetch_related("items")
    )


class DeliveryMineListView(generics.ListAPIView):
    """GET /api/delivery/mine/?status=packed|shipped|out_for_delivery|delivered|active"""

    permission_classes = [IsDeliveryPartner]
    serializer_class = DeliveryMineSerializer
    ordering = ["-assigned_at", "-id"]

    def get_queryset(self):
        qs = partner_shipments(self.request.user)
        wanted = self.request.query_params.get("status", "")
        if wanted == "active":
            qs = qs.exclude(status__in=[ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED])
        elif wanted:
            qs = qs.filter(status=wanted)
        return qs


class DeliveryActionView(APIView):
    """POST /api/delivery/<number>/claim|release|pickup|start|deliver/"""

    permission_classes = [IsDeliveryPartner]
    action = None

    def get_throttles(self):
        base = super().get_throttles()
        return base + [OtpThrottle()] if self.action == "deliver" else base

    def post(self, request, number):
        user = request.user
        if self.action == "claim":
            services.claim_shipment(user, number)
        elif self.action == "release":
            services.release_shipment(user, number)
        elif self.action == "pickup":
            services.pickup_shipment(user, number)
        elif self.action == "start":
            services.start_delivery(user, number)
        else:
            otp = str(request.data.get("otp", "")).strip()
            if not (otp.isdigit() and len(otp) == 6):
                raise BadRequest("Enter the 6 digit delivery code.")
            services.complete_delivery(user, number, otp)
        shipment = get_object_or_404(partner_shipments(user), number=number) if self.action != "release" else None
        return Response(DeliveryMineSerializer(shipment).data if shipment else {"detail": "Parcel given back."})


class DeliverySummaryView(APIView):
    """GET /api/delivery/summary/   my numbers"""

    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        from django.utils import timezone

        mine = Shipment.objects.filter(delivery_partner=request.user)
        done = mine.filter(status=ShipmentStatus.DELIVERED)
        today = done.filter(delivered_at__date=timezone.localdate())

        def agg(qs):
            row = qs.aggregate(parcels=Count("id"), cash=Sum("cash_collected"), fees=Sum("partner_fee"))
            return {k: (v or 0) for k, v in row.items()}

        return Response({
            "active": mine.exclude(status__in=[ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED]).count(),
            "today": agg(today),
            "total": agg(done),
            "max_active": settings.MAX_ACTIVE_DELIVERIES,
            "cash_in_hand": finance.partner_cash(request.user)["balance"],
        })
