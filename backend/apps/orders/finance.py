"""
Money bookkeeping: what delivery partners owe ShopKart (COD cash) and what ShopKart owes sellers.

  Partner cash in hand = cash collected on delivered parcels  - cash deposits recorded
  Seller balance       = seller amount on delivered parcels   - payouts recorded

Balances are always calculated from the records, never stored, so they cannot drift.
Recording a deposit or payout locks the person's row first, so two staff members clicking at the
same time cannot record more than is owed.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.users.exceptions import BadRequest
from apps.users.models import Role, User

from .models import CashDeposit, SellerPayout, Shipment, ShipmentStatus

ZERO = Decimal("0.00")


def _sum(qs, field):
    return qs.aggregate(total=Sum(field))["total"] or ZERO


def partner_cash(partner):
    done = Shipment.objects.filter(delivery_partner=partner, status=ShipmentStatus.DELIVERED)
    collected = _sum(done, "cash_collected")
    deposited = _sum(CashDeposit.objects.filter(partner=partner), "amount")
    return {"collected": collected, "deposited": deposited, "balance": collected - deposited}


def seller_money(seller):
    done = Shipment.objects.filter(seller=seller, status=ShipmentStatus.DELIVERED)
    earned = _sum(done, "seller_amount")
    paid = _sum(SellerPayout.objects.filter(seller=seller), "amount")
    return {"earned": earned, "paid": paid, "balance": earned - paid}


def bank_info(store):
    """Where to send the money. The account number is masked, like everywhere else in the API."""
    if not store or not store.payout_ready:
        return None
    return {
        "holder": store.bank_account_holder, "bank": store.bank_name,
        "account": store.bank_account_masked, "ifsc": store.bank_ifsc,
    }


def partner_rows():
    """One row per delivery partner who has collected or deposited anything."""
    collected = dict(
        Shipment.objects.filter(status=ShipmentStatus.DELIVERED, delivery_partner__isnull=False)
        .values_list("delivery_partner").annotate(t=Sum("cash_collected"))
    )
    deposited = dict(CashDeposit.objects.values_list("partner").annotate(t=Sum("amount")))
    ids = set(collected) | set(deposited)
    rows = []
    for user in User.objects.filter(pk__in=ids, role=Role.DELIVERY):
        c, d = collected.get(user.pk) or ZERO, deposited.get(user.pk) or ZERO
        rows.append({
            "id": user.pk, "name": user.full_name, "email": user.email, "phone": user.phone,
            "collected": c, "deposited": d, "balance": c - d,
        })
    rows.sort(key=lambda r: (-r["balance"], r["name"]))
    return rows


def seller_rows():
    earned = dict(
        Shipment.objects.filter(status=ShipmentStatus.DELIVERED).values_list("seller").annotate(t=Sum("seller_amount"))
    )
    paid = dict(SellerPayout.objects.values_list("seller").annotate(t=Sum("amount")))
    ids = set(earned) | set(paid)
    rows = []
    for user in User.objects.filter(pk__in=ids, role=Role.SELLER).select_related("store"):
        e, p = earned.get(user.pk) or ZERO, paid.get(user.pk) or ZERO
        store = getattr(user, "store", None)
        rows.append({
            "id": user.pk, "name": user.full_name, "email": user.email,
            "store": store.store_name if store else None,
            "bank": bank_info(store),
            "earned": e, "paid": p, "balance": e - p,
        })
    rows.sort(key=lambda r: (-r["balance"], r["name"]))
    return rows


def record_deposit(partner_id, amount, note, actor):
    with transaction.atomic():
        partner = User.objects.select_for_update().filter(pk=partner_id, role=Role.DELIVERY).first()
        if partner is None:
            raise User.DoesNotExist
        balance = partner_cash(partner)["balance"]
        if amount > balance:
            raise BadRequest(f"This partner holds only ₹{balance}. You cannot record a larger deposit.")
        return CashDeposit.objects.create(partner=partner, amount=amount, note=note, recorded_by=actor)


def record_payout(seller_id, amount, reference, note, actor):
    with transaction.atomic():
        seller = User.objects.select_for_update().filter(pk=seller_id, role=Role.SELLER).first()
        if seller is None:
            raise User.DoesNotExist
        store = getattr(seller, "store", None)
        if not store or not store.payout_ready:
            raise BadRequest("This seller has not added bank details yet.")
        balance = seller_money(seller)["balance"]
        if amount > balance:
            raise BadRequest(f"ShopKart owes this seller only ₹{balance}. You cannot pay more than that.")
        return SellerPayout.objects.create(seller=seller, amount=amount, reference=reference, note=note, paid_by=actor)
