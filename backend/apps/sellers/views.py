from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.users.models import Role, User
from apps.users.permissions import IsAdminRole, IsSeller, IsStaffRole

from .models import SellerProfile
from .serializers import (
    AdminCommissionSerializer,
    AdminStoreSerializer,
    PublicStoreSerializer,
    SellerStoreSerializer,
)


class SensitiveWriteThrottle(UserRateThrottle):
    """Saving a store asks for the password, so limit attempts to stop password guessing."""

    scope = "sensitive"

    def allow_request(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return super().allow_request(request, view)


# ================================================================ Seller (own store)
class SellerStoreView(APIView):
    """
    GET   /api/seller/store/   own store (404 until it is created)
    PUT   /api/seller/store/   create the store, or save the whole form
    PATCH /api/seller/store/   change some fields
    """

    permission_classes = [IsSeller]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    throttle_classes = [UserRateThrottle, SensitiveWriteThrottle]

    def _profile(self, request):
        return SellerProfile.objects.filter(user=request.user).first()

    def get(self, request):
        profile = self._profile(request)
        if not profile:
            return Response({"detail": "Store profile not created yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(SellerStoreSerializer(profile, context={"request": request}).data)

    def put(self, request):
        existing = self._profile(request)
        serializer = SellerStoreSerializer(existing, data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        profile = serializer.save() if existing else serializer.save(user=request.user)
        code = status.HTTP_200_OK if existing else status.HTTP_201_CREATED
        return Response(SellerStoreSerializer(profile, context={"request": request}).data, status=code)

    def patch(self, request):
        profile = self._profile(request)
        if not profile:
            return Response({"detail": "Create your store profile first."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SellerStoreSerializer(profile, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        return Response(SellerStoreSerializer(profile, context={"request": request}).data)


# ================================================================ Public
class PublicStoreView(generics.RetrieveAPIView):
    """GET /api/stores/<slug>/  public store page details (no login needed)."""

    serializer_class = PublicStoreSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    lookup_field = "slug"

    def get_queryset(self):
        # Only stores of approved, active sellers
        return SellerProfile.objects.filter(user__is_active=True, user__is_approved=True).select_related("user")

    def get_object(self):
        profile = super().get_object()
        if not profile.is_complete:
            raise Http404
        return profile


# ================================================================ Admin panel
class AdminSellerStoreView(APIView):
    """
    GET   /api/admin/users/<id>/store/   Staff and Admin: store details (secrets are masked)
    PATCH /api/admin/users/<id>/store/   Admin only: {"commission_percent": 12.5}
    """

    def get_permissions(self):
        return [IsAdminRole()] if self.request.method == "PATCH" else [IsStaffRole()]

    def _profile(self, pk):
        seller = get_object_or_404(User, pk=pk, role=Role.SELLER)
        return get_object_or_404(SellerProfile.objects.select_related("user"), user=seller)

    def get(self, request, pk):
        return Response(AdminStoreSerializer(self._profile(pk)).data)

    def patch(self, request, pk):
        profile = self._profile(pk)
        serializer = AdminCommissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile.commission_percent = serializer.validated_data["commission_percent"]
        profile.save(update_fields=["commission_percent", "updated_at"])
        return Response(AdminStoreSerializer(profile).data)
