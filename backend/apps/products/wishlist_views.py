"""Wishlist: a customer's saved products. Everything here is scoped to the logged in customer."""
from django.conf import settings
from django.db import transaction
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.exceptions import BadRequest
from apps.users.models import User
from apps.users.permissions import IsCustomer

from .models import Product, WishlistItem
from .serializers import ProductListSerializer


def wishlist_ids(user):
    """Ids of saved products that customers can still see (used for the heart icons)."""
    return list(
        WishlistItem.objects.filter(user=user, product__in=Product.objects.public())
        .values_list("product_id", flat=True)
    )


class WishlistView(generics.ListAPIView):
    """GET /api/wishlist/   saved products, newest first. Hidden products are left out."""

    serializer_class = ProductListSerializer
    permission_classes = [IsCustomer]
    filter_backends = []

    def get_queryset(self):
        return (
            Product.objects.public()
            .filter(wishlisted__user=self.request.user)
            .select_related("category", "seller__store")
            .prefetch_related("images")
            .order_by("-wishlisted__added_at")
        )

    def post(self, request):
        """POST /api/wishlist/ {"product_id": 5}  (saving twice is harmless)"""
        try:
            product_id = int(request.data.get("product_id"))
        except (TypeError, ValueError):
            raise BadRequest("product_id is required.")
        with transaction.atomic():
            User.objects.select_for_update().get(pk=request.user.pk)
            product = Product.objects.public().filter(pk=product_id).first()
            if product is None:
                raise BadRequest("This product is not available.")
            if (not WishlistItem.objects.filter(user=request.user, product=product).exists()
                    and WishlistItem.objects.filter(user=request.user).count() >= settings.MAX_WISHLIST_ITEMS):
                raise BadRequest(f"Your wishlist can hold at most {settings.MAX_WISHLIST_ITEMS} products.")
            _, created = WishlistItem.objects.get_or_create(user=request.user, product=product)
        return Response({"ids": wishlist_ids(request.user)},
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class WishlistIdsView(APIView):
    """GET /api/wishlist/ids/"""

    permission_classes = [IsCustomer]

    def get(self, request):
        return Response({"ids": wishlist_ids(request.user)})


class WishlistRemoveView(APIView):
    """DELETE /api/wishlist/<product_id>/"""

    permission_classes = [IsCustomer]

    def delete(self, request, product_id):
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response({"ids": wishlist_ids(request.user)})
