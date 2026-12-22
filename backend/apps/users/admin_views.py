"""
APIs used by the ShopKart Admin Panel (the React dashboard, not Django admin).

Who can do what:
  Staff  - see and manage Customers, Sellers and Delivery Partners (approve, block).
  Admin  - everything Staff can do, plus see/block Staff and create new Staff members.
  Nobody - can change an Admin account through the API (done from the server only),
           and nobody can change their own account here.
"""
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Shipment, ShipmentStatus
from apps.products.models import Product

from .models import Role, User
from .permissions import IsAdminRole, IsStaffRole
from .serializers import AdminUserSerializer, AdminUserUpdateSerializer, StaffCreateSerializer
from .services import revoke_user_sessions


class AdminUserListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/admin/users/?role=&is_approved=&is_active=&search=&page=
    POST /api/admin/users/   (Admin only) creates a Staff member
    """

    filterset_fields = ["role", "is_approved", "is_active"]
    search_fields = ["email", "full_name", "phone"]
    ordering_fields = ["date_joined", "full_name"]
    ordering = ["-date_joined"]

    def get_permissions(self):
        return [IsAdminRole()] if self.request.method == "POST" else [IsStaffRole()]

    def get_serializer_class(self):
        return StaffCreateSerializer if self.request.method == "POST" else AdminUserSerializer

    def get_queryset(self):
        queryset = User.objects.all()
        if self.request.user.role == Role.STAFF:
            # Staff never see other Staff or Admin accounts
            queryset = queryset.exclude(role__in=[Role.STAFF, Role.ADMIN])
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = StaffCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(AdminUserSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUserDetailView(APIView):
    """PATCH /api/admin/users/<id>/  body: {"is_approved": true} and/or {"is_active": false}"""

    permission_classes = [IsStaffRole]

    def get_user(self, request, pk):
        # Not reachable at all: Admin accounts and your own account.
        queryset = User.objects.exclude(role=Role.ADMIN).exclude(pk=request.user.pk)
        if request.user.role == Role.STAFF:
            queryset = queryset.exclude(role=Role.STAFF)
        return get_object_or_404(queryset, pk=pk)

    def patch(self, request, pk):
        user = self.get_user(request, pk)
        serializer = AdminUserUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if serializer.validated_data.get("is_active") is False:
            revoke_user_sessions(user)
        return Response(AdminUserSerializer(user).data)


class AdminStatsView(APIView):
    """GET /api/admin/stats/  numbers for the dashboard cards."""

    permission_classes = [IsStaffRole]

    def get(self, request):
        by_role = dict(User.objects.values_list("role").annotate(n=Count("id")))
        pending = User.objects.filter(is_approved=False, is_active=True)
        products = dict(Product.objects.values_list("status").annotate(n=Count("id")))
        shipments = dict(Shipment.objects.values_list("status").annotate(n=Count("id")))
        delivered = Shipment.objects.filter(status=ShipmentStatus.DELIVERED).aggregate(
            sales=Sum("subtotal"), commission=Sum("commission_amount")
        )
        return Response({
            "users": {
                "customers": by_role.get(Role.CUSTOMER, 0),
                "sellers": by_role.get(Role.SELLER, 0),
                "delivery": by_role.get(Role.DELIVERY, 0),
                "staff": by_role.get(Role.STAFF, 0),
            },
            "pending_approvals": {
                "sellers": pending.filter(role=Role.SELLER).count(),
                "delivery": pending.filter(role=Role.DELIVERY).count(),
            },
            "products": {
                "pending": products.get(Product.Status.PENDING, 0),
                "approved": products.get(Product.Status.APPROVED, 0),
                "rejected": products.get(Product.Status.REJECTED, 0),
            },
            "orders": {
                "to_confirm": shipments.get(ShipmentStatus.PLACED, 0),
                "to_assign": Shipment.objects.filter(status=ShipmentStatus.PACKED, delivery_partner__isnull=True).count(),
                "in_progress": sum(
                    shipments.get(x, 0) for x in (
                        ShipmentStatus.CONFIRMED, ShipmentStatus.PACKED,
                        ShipmentStatus.SHIPPED, ShipmentStatus.OUT_FOR_DELIVERY,
                    )
                ),
                "delivered": shipments.get(ShipmentStatus.DELIVERED, 0),
                "cancelled": shipments.get(ShipmentStatus.CANCELLED, 0),
                "sales": delivered["sales"] or 0,
                "commission": delivered["commission"] or 0,
            },
        })
