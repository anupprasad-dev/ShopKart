from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.products.models import Product
from apps.users.exceptions import BadRequest
from apps.users.permissions import IsCustomer, IsSeller, IsStaffRole

from . import services
from .models import Review
from .serializers import (
    AdminReviewSerializer,
    HideSerializer,
    MyReviewSerializer,
    ReplySerializer,
    ReviewSerializer,
    ReviewWriteSerializer,
    SellerReviewSerializer,
)


class ReviewWriteThrottle(UserRateThrottle):
    """Writing is limited (30 per hour). Reading is not."""

    scope = "review"

    def allow_request(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return super().allow_request(request, view)


def public_product(slug):
    return get_object_or_404(Product.objects.public(), slug=slug)


# ------------------------------------------------------------------ public + customer
class ProductReviewsView(generics.ListCreateAPIView):
    """
    GET  /api/products/<slug>/reviews/?rating=&ordering=   visible reviews plus the star summary (anyone)
    POST /api/products/<slug>/reviews/   {"rating": 5, "title": "", "comment": ""}   (customers who received it)
    """

    serializer_class = ReviewSerializer
    filterset_fields = ["rating"]
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at", "-id"]
    throttle_classes = [UserRateThrottle, ReviewWriteThrottle]

    def get_permissions(self):
        return [IsCustomer()] if self.request.method == "POST" else [AllowAny()]

    def get_queryset(self):
        product = public_product(self.kwargs["slug"])
        return Review.objects.filter(product=product, is_visible=True).select_related("customer")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        product = public_product(kwargs["slug"])
        response.data["summary"] = services.summary_for(product.pk)
        return response

    def create(self, request, *args, **kwargs):
        product = public_product(kwargs["slug"])
        serializer = ReviewWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not services.has_purchased(request.user, product):
            raise BadRequest("You can review a product after it has been delivered to you.")
        try:
            with transaction.atomic():
                review = Review.objects.create(product=product, customer=request.user, **serializer.validated_data)
        except IntegrityError:
            raise BadRequest("You have already reviewed this product. You can edit your review instead.")
        services.refresh_rating(product.pk)
        return Response(MyReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class MyProductReviewView(APIView):
    """GET /api/products/<slug>/reviews/mine/   can I review this product, and what did I write?"""

    permission_classes = [IsCustomer]

    def get(self, request, slug):
        product = public_product(slug)
        review = Review.objects.filter(product=product, customer=request.user).select_related("customer").first()
        return Response({
            "can_review": review is None and services.has_purchased(request.user, product),
            "review": MyReviewSerializer(review).data if review else None,
        })


class ReviewDetailView(APIView):
    """PATCH or DELETE /api/reviews/<id>/   my own review only (anyone else's gives 404)"""

    permission_classes = [IsCustomer]
    throttle_classes = [UserRateThrottle, ReviewWriteThrottle]

    def _review(self, request, pk):
        return get_object_or_404(Review.objects.select_related("customer"), pk=pk, customer=request.user)

    def patch(self, request, pk):
        review = self._review(request, pk)
        serializer = ReviewWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(review, field, value)
        review.save()
        services.refresh_rating(review.product_id)
        return Response(MyReviewSerializer(review).data)

    def delete(self, request, pk):
        review = self._review(request, pk)
        product_id = review.product_id
        review.delete()
        services.refresh_rating(product_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ seller
class SellerReviewListView(generics.ListAPIView):
    """GET /api/seller/reviews/?rating=&replied=true|false   reviews of my own products"""

    permission_classes = [IsSeller]
    serializer_class = SellerReviewSerializer
    filterset_fields = ["rating"]

    def get_queryset(self):
        qs = Review.objects.filter(product__seller=self.request.user, is_visible=True).select_related("customer", "product")
        replied = self.request.query_params.get("replied")
        if replied == "true":
            qs = qs.exclude(seller_reply="")
        elif replied == "false":
            qs = qs.filter(seller_reply="")
        return qs


class SellerReplyView(APIView):
    """POST /api/seller/reviews/<id>/reply/ {"reply": "..."} (also edits)    DELETE removes the reply"""

    permission_classes = [IsSeller]
    throttle_classes = [UserRateThrottle, ReviewWriteThrottle]

    def _review(self, request, pk):
        return get_object_or_404(
            Review.objects.select_related("customer", "product"), pk=pk, product__seller=request.user, is_visible=True
        )

    def post(self, request, pk):
        review = self._review(request, pk)
        serializer = ReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review.seller_reply = serializer.validated_data["reply"]
        review.seller_replied_at = timezone.now()
        review.save(update_fields=["seller_reply", "seller_replied_at", "updated_at"])
        return Response(SellerReviewSerializer(review).data)

    def delete(self, request, pk):
        review = self._review(request, pk)
        review.seller_reply = ""
        review.seller_replied_at = None
        review.save(update_fields=["seller_reply", "seller_replied_at", "updated_at"])
        return Response(SellerReviewSerializer(review).data)


# ------------------------------------------------------------------ staff / admin
class AdminReviewListView(generics.ListAPIView):
    """GET /api/admin/reviews/?is_visible=&rating=&search=   every review, including hidden ones"""

    permission_classes = [IsStaffRole]
    serializer_class = AdminReviewSerializer
    filterset_fields = ["is_visible", "rating"]
    search_fields = ["comment", "title", "product__name", "customer__email", "customer__full_name"]
    ordering = ["-created_at", "-id"]

    def get_queryset(self):
        return Review.objects.select_related("customer", "product__seller__store")


class AdminReviewActionView(APIView):
    """POST /api/admin/reviews/<id>/hide/ {"reason": "..."}   or   /unhide/"""

    permission_classes = [IsStaffRole]
    action = None

    def _review(self, pk):
        return get_object_or_404(Review.objects.select_related("customer", "product__seller__store"), pk=pk)

    def post(self, request, pk):
        review = self._review(pk)
        if self.action == "hide":
            serializer = HideSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            review.is_visible = False
            review.hidden_reason = serializer.validated_data["reason"]
            review.hidden_by = request.user
            review.hidden_at = timezone.now()
        else:
            review.is_visible = True
            review.hidden_reason, review.hidden_by, review.hidden_at = "", None, None
        review.save(update_fields=["is_visible", "hidden_reason", "hidden_by", "hidden_at", "updated_at"])
        services.refresh_rating(review.product_id)
        return Response(AdminReviewSerializer(review).data)


class AdminReplyDeleteView(APIView):
    """DELETE /api/admin/reviews/<id>/reply/   removes a seller reply that breaks the rules"""

    permission_classes = [IsStaffRole]

    def delete(self, request, pk):
        review = get_object_or_404(Review.objects.select_related("customer", "product__seller__store"), pk=pk)
        review.seller_reply = ""
        review.seller_replied_at = None
        review.save(update_fields=["seller_reply", "seller_replied_at", "updated_at"])
        return Response(AdminReviewSerializer(review).data)
