from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.products.models import Product
from apps.users.exceptions import BadRequest
from apps.users.permissions import IsCustomer

from .models import Cart, CartItem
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
