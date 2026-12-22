from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.sellers.exceptions import StoreProfileRequired
from apps.users.permissions import IsAdminRole, IsSeller, IsStaffRole

from .filters import ProductFilter
from .models import Category, Product, ProductImage
from .serializers import (
    AdminCategorySerializer,
    CategorySerializer,
    ProductDetailSerializer,
    ProductImageSerializer,
    ProductImageUpdateSerializer,
    ProductImageUploadSerializer,
    ProductListSerializer,
    RejectSerializer,
    SellerProductSerializer,
    StaffProductSerializer,
)


# ================================================================ Public (no login needed)
class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    authentication_classes = []  # an expired token must not break public pages
    pagination_class = None
    filter_backends = []
    queryset = Category.objects.filter(is_active=True)


class ProductListView(generics.ListAPIView):
    """GET /api/products/?search=&category=<slug>&min_price=&max_price=&brand=&in_stock=&ordering="""

    serializer_class = ProductListSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    filterset_class = ProductFilter
    search_fields = ["name", "brand", "description", "category__name"]
    ordering_fields = ["price", "created_at", "rating_average", "rating_count"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Product.objects.public().select_related("category", "seller__store").prefetch_related("images")


class ProductDetailView(generics.RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    lookup_field = "slug"

    def get_queryset(self):
        return Product.objects.public().select_related("category", "seller__store").prefetch_related("images")


# ================================================================ Seller
class SellerProductQuerysetMixin:
    permission_classes = [IsSeller]

    def get_queryset(self):
        # A seller can only ever see and change their own products
        return (
            Product.objects.filter(seller=self.request.user)
            .select_related("category")
            .prefetch_related("images")
        )


class SellerProductListCreateView(SellerProductQuerysetMixin, generics.ListCreateAPIView):
    serializer_class = SellerProductSerializer
    filterset_fields = ["status", "is_active", "category"]
    search_fields = ["name", "brand"]
    ordering_fields = ["created_at", "price", "stock"]

    def perform_create(self, serializer):
        # A seller must set up the store (name, pickup address, phone) before listing products
        store = getattr(self.request.user, "store", None)
        if not store or not store.is_complete:
            raise StoreProfileRequired()
        serializer.save(seller=self.request.user, status=Product.Status.PENDING)


class SellerProductDetailView(SellerProductQuerysetMixin, generics.RetrieveUpdateAPIView):
    serializer_class = SellerProductSerializer
    http_method_names = ["get", "patch", "head", "options"]


class SellerProductImageCreateView(APIView):
    """POST /api/seller/products/<id>/images/ (multipart form: image, alt)"""

    permission_classes = [IsSeller]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [UserRateThrottle, ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request, pk):
        serializer = ProductImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            # Lock the product row so two simultaneous uploads cannot exceed the limit
            product = get_object_or_404(
                Product.objects.select_for_update().filter(seller=request.user), pk=pk
            )
            count = product.images.count()
            if count >= settings.MAX_PRODUCT_IMAGES:
                return Response(
                    {"detail": f"A product can have at most {settings.MAX_PRODUCT_IMAGES} images."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            image = ProductImage.objects.create(
                product=product,
                image=serializer.validated_data["image"],
                alt=serializer.validated_data.get("alt", ""),
                is_primary=(count == 0),  # the first image becomes the main image
                position=count,
            )
        return Response(ProductImageSerializer(image).data, status=status.HTTP_201_CREATED)


class SellerProductImageDetailView(APIView):
    """PATCH (alt, position, is_primary) and DELETE for a single image."""

    permission_classes = [IsSeller]

    def get_image(self, request, pk, image_id):
        return get_object_or_404(
            ProductImage.objects.select_related("product"),
            pk=image_id, product_id=pk, product__seller=request.user,
        )

    def patch(self, request, pk, image_id):
        image = self.get_image(request, pk, image_id)
        serializer = ProductImageUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            if "alt" in data:
                image.alt = data["alt"]
            if "position" in data:
                image.position = data["position"]
            if data.get("is_primary"):
                image.product.images.exclude(pk=image.pk).update(is_primary=False)
                image.is_primary = True
            image.save()
        return Response(ProductImageSerializer(image).data)

    def delete(self, request, pk, image_id):
        image = self.get_image(request, pk, image_id)
        product, was_primary = image.product, image.is_primary
        with transaction.atomic():
            image.delete()
            if was_primary:
                next_image = product.images.first()
                if next_image:
                    next_image.is_primary = True
                    next_image.save(update_fields=["is_primary"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# ================================================================ Admin panel (Staff and Admin)
class AdminCategoryMixin:
    serializer_class = AdminCategorySerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        # Staff and Admin also see hidden (inactive) categories
        return Category.objects.select_related("parent").annotate(product_count=Count("products"))


class AdminCategoryListCreateView(AdminCategoryMixin, generics.ListCreateAPIView):
    """GET /api/admin/categories/ (all, not paginated)   POST /api/admin/categories/"""

    permission_classes = [IsStaffRole]
    pagination_class = None
    filter_backends = []


class AdminCategoryDetailView(AdminCategoryMixin, generics.RetrieveUpdateDestroyAPIView):
    """PATCH: rename, change parent, hide/show, change image. DELETE is Admin only."""

    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_permissions(self):
        return [IsAdminRole()] if self.request.method == "DELETE" else [IsStaffRole()]

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        if category.products.exists() or category.children.exists():
            return Response(
                {"detail": "This category is in use (it has products or sub categories). Hide it instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        category.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffProductListView(generics.ListAPIView):
    """GET /api/admin/products/?status=pending"""

    serializer_class = StaffProductSerializer
    permission_classes = [IsStaffRole]
    filterset_fields = ["status", "category"]
    search_fields = ["name", "brand", "seller__email", "seller__full_name"]
    ordering_fields = ["created_at", "price"]

    def get_queryset(self):
        return Product.objects.select_related("category", "seller").prefetch_related("images")


class StaffProductDecisionView(APIView):
    """POST /api/admin/products/<id>/approve/  or  /reject/ (body: {"reason": "..."})"""

    permission_classes = [IsStaffRole]
    decision = None  # set in urls.py: "approve" or "reject"

    def post(self, request, pk):
        product = get_object_or_404(Product.objects.select_related("seller"), pk=pk)

        if self.decision == "approve":
            if not product.images.exists():
                return Response(
                    {"detail": "A product needs at least one image before it can be approved."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            product.status = Product.Status.APPROVED
            product.rejection_reason = ""
        else:
            serializer = RejectSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            product.status = Product.Status.REJECTED
            product.rejection_reason = serializer.validated_data["reason"]

        product.reviewed_by = request.user
        product.reviewed_at = timezone.now()
        product.save(update_fields=["status", "rejection_reason", "reviewed_by", "reviewed_at", "updated_at"])
        return Response(StaffProductSerializer(product).data)
