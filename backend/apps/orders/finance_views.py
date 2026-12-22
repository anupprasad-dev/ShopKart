"""Admin Panel money pages: cash from delivery partners, payouts to sellers, and reports."""
import csv
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.exceptions import BadRequest
from apps.users.models import Role, User
from apps.users.permissions import IsAdminRole, IsDeliveryPartner, IsSeller, IsStaffRole

from . import finance
from .models import CashDeposit, OrderItem, SellerPayout, Shipment, ShipmentStatus

MONEY = dict(max_digits=12, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("10000000"))


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**MONEY)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class PayoutSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**MONEY)
    reference = serializers.CharField(max_length=50)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")

    def validate_reference(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter the bank reference number.")
        return value


def deposit_row(d):
    return {
        "id": d.id, "amount": d.amount, "note": d.note, "created_at": d.created_at,
        "recorded_by": d.recorded_by.full_name if d.recorded_by else None,
    }


def payout_row(p):
    return {
        "id": p.id, "amount": p.amount, "reference": p.reference, "note": p.note, "created_at": p.created_at,
        "paid_by": p.paid_by.full_name if p.paid_by else None,
    }


# ------------------------------------------------------------------ cash from delivery partners
class AdminCashListView(APIView):
    """GET /api/admin/cash/   every partner with cash collected, handed over, and still in hand"""

    permission_classes = [IsStaffRole]

    def get(self, request):
        rows = finance.partner_rows()
        return Response({
            "partners": rows,
            "total_balance": sum((r["balance"] for r in rows), Decimal("0.00")),
        })


class AdminCashDepositView(APIView):
    """
    GET  /api/admin/cash/<partner id>/deposits/   history
    POST /api/admin/cash/<partner id>/deposits/   {"amount": 500, "note": ""}  cash received from the partner
    """

    permission_classes = [IsStaffRole]

    def get(self, request, pk):
        partner = get_object_or_404(User, pk=pk, role=Role.DELIVERY)
        deposits = CashDeposit.objects.filter(partner=partner).select_related("recorded_by")[:100]
        return Response({**finance.partner_cash(partner), "deposits": [deposit_row(d) for d in deposits]})

    def post(self, request, pk):
        serializer = DepositSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            deposit = finance.record_deposit(pk, serializer.validated_data["amount"], serializer.validated_data["note"], request.user)
        except User.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        partner = deposit.partner
        return Response({**finance.partner_cash(partner), "deposit": deposit_row(deposit)}, status=status.HTTP_201_CREATED)


class DeliveryDepositsView(APIView):
    """GET /api/delivery/deposits/   the partner's own cash balance and what they handed over"""

    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        deposits = CashDeposit.objects.filter(partner=request.user).select_related("recorded_by")[:50]
        return Response({**finance.partner_cash(request.user), "deposits": [deposit_row(d) for d in deposits]})


# ------------------------------------------------------------------ payouts to sellers
class AdminPayoutListView(APIView):
    """GET /api/admin/payouts/   every seller with earnings, payouts made, and what is still owed"""

    permission_classes = [IsStaffRole]

    def get(self, request):
        rows = finance.seller_rows()
        return Response({"sellers": rows, "total_balance": sum((r["balance"] for r in rows), Decimal("0.00"))})


class AdminPayoutDetailView(APIView):
    """
    GET  /api/admin/payouts/<seller id>/   history (Staff, Admin)
    POST /api/admin/payouts/<seller id>/   {"amount": 900, "reference": "UTR123", "note": ""}  (Admin only)
    """

    def get_permissions(self):
        return [IsAdminRole()] if self.request.method == "POST" else [IsStaffRole()]

    def get(self, request, pk):
        seller = get_object_or_404(User, pk=pk, role=Role.SELLER)
        payouts = SellerPayout.objects.filter(seller=seller).select_related("paid_by")[:100]
        return Response({**finance.seller_money(seller), "payouts": [payout_row(p) for p in payouts]})

    def post(self, request, pk):
        serializer = PayoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            payout = finance.record_payout(pk, d["amount"], d["reference"], d["note"], request.user)
        except User.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({**finance.seller_money(payout.seller), "payout": payout_row(payout)}, status=status.HTTP_201_CREATED)


class SellerPayoutsView(APIView):
    """GET /api/seller/payouts/   what the seller has been paid"""

    permission_classes = [IsSeller]

    def get(self, request):
        payouts = SellerPayout.objects.filter(seller=request.user).select_related("paid_by")[:100]
        return Response({**finance.seller_money(request.user), "payouts": [payout_row(p) for p in payouts]})


# ------------------------------------------------------------------ reports
def read_days(request, default=30):
    try:
        days = int(request.query_params.get("days", default))
    except ValueError:
        raise BadRequest("days must be a number.")
    if not 1 <= days <= 365:
        raise BadRequest("days must be between 1 and 365.")
    return days


class AdminReportView(APIView):
    """GET /api/admin/reports/?days=30   sales, commission, top sellers and products, money owed"""

    permission_classes = [IsStaffRole]

    def get(self, request):
        days = read_days(request)
        today = timezone.localdate()
        start = today - timedelta(days=days - 1)
        S = ShipmentStatus

        placed = dict(
            Shipment.objects.filter(created_at__date__gte=start)
            .annotate(d=TruncDate("created_at")).values_list("d").annotate(n=Count("id"))
        )
        delivered_qs = Shipment.objects.filter(status=S.DELIVERED, delivered_at__date__gte=start)
        by_day = {
            row["d"]: row
            for row in delivered_qs.annotate(d=TruncDate("delivered_at")).values("d").annotate(
                n=Count("id"), sales=Sum("subtotal"), commission=Sum("commission_amount")
            )
        }
        daily = []
        for i in range(days):
            day = start + timedelta(days=i)
            row = by_day.get(day)
            daily.append({
                "date": day,
                "placed": placed.get(day, 0),
                "delivered": row["n"] if row else 0,
                "sales": row["sales"] if row else 0,
                "commission": row["commission"] if row else 0,
            })

        totals = delivered_qs.aggregate(parcels=Count("id"), sales=Sum("subtotal"), commission=Sum("commission_amount"))
        sellers = (
            delivered_qs.values("seller").annotate(n=Count("id"), sales=Sum("subtotal"), commission=Sum("commission_amount"))
            .order_by("-sales")[:5]
        )
        names = {u.pk: u for u in User.objects.filter(pk__in=[s["seller"] for s in sellers]).select_related("store")}
        top_sellers = [
            {
                "id": s["seller"],
                "name": (getattr(names[s["seller"]], "store", None) and names[s["seller"]].store.store_name) or names[s["seller"]].full_name,
                "parcels": s["n"], "sales": s["sales"], "commission": s["commission"],
            }
            for s in sellers
        ]
        top_products = list(
            OrderItem.objects.filter(shipment__in=delivered_qs).values("product_name")
            .annotate(units=Sum("quantity"), revenue=Sum("line_total")).order_by("-units", "-revenue")[:5]
        )
        partner_rows = finance.partner_rows()
        seller_rows = finance.seller_rows()
        return Response({
            "days": days,
            "from": start,
            "to": today,
            "totals": {
                "placed": sum(d["placed"] for d in daily),
                "delivered": totals["parcels"] or 0,
                "sales": totals["sales"] or 0,
                "commission": totals["commission"] or 0,
                "cancelled": Shipment.objects.filter(status=S.CANCELLED, cancelled_at__date__gte=start).count(),
            },
            "daily": daily,
            "top_sellers": top_sellers,
            "top_products": top_products,
            "owed": {
                "cash_with_partners": sum((r["balance"] for r in partner_rows), Decimal("0.00")),
                "payable_to_sellers": sum((r["balance"] for r in seller_rows), Decimal("0.00")),
            },
        })


def safe_cell(value):
    """Stops spreadsheet formula injection: a cell starting with = + - @ would run as a formula in Excel."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


class AdminReportExportView(APIView):
    """GET /api/admin/reports/export/?days=30   delivered parcels as a CSV file (Admin only)"""

    permission_classes = [IsAdminRole]

    def get(self, request):
        days = read_days(request)
        start = timezone.localdate() - timedelta(days=days - 1)
        rows = (
            Shipment.objects.filter(status=ShipmentStatus.DELIVERED, delivered_at__date__gte=start)
            .select_related("order", "seller__store").order_by("delivered_at", "id")[:20000]
        )
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="shopkart-delivered-{timezone.localdate():%Y%m%d}.csv"'
        writer = csv.writer(response)
        writer.writerow(["Parcel", "Order", "Delivered on", "Store", "Sale", "Commission %", "Commission", "Seller amount", "Cash collected"])
        for s in rows:
            store = getattr(s.seller, "store", None)
            writer.writerow([safe_cell(v) for v in (
                s.number, s.order.number, timezone.localtime(s.delivered_at).strftime("%Y-%m-%d"),
                store.store_name if store else s.seller.email,
                s.subtotal, s.commission_percent, s.commission_amount, s.seller_amount, s.cash_collected,
            )])
        return response
