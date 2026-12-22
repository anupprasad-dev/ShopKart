import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.users.models import User

from .models import CashDeposit, OrderItem, SellerPayout, Shipment, ShipmentStatus
from .test_delivery import DeliveryBase
from .tests import PASSWORD, login, mk

D = Decimal


class FinanceBase(DeliveryBase):
    def setUp(self):
        super().setUp()
        self.admin_user = User.objects.create_superuser("boss@x.com", PASSWORD, full_name="Boss")
        self.admin = login(self.admin_user)

    def deliver(self, price=100, qty=1, client=None):
        """Places, packs and delivers one parcel. Returns its number."""
        number = self.packed(qty=qty, price=price)
        self.out_for_delivery(number, client)
        r = (client or self.d1).post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        return number

    def add_bank(self):
        store = self.seller.store
        store.pan_number = "ABCDE1234F"
        store.bank_account_holder = "Odisha Crafts"
        store.bank_name = "HDFC"
        store.bank_account_number = "123456789012"
        store.bank_ifsc = "HDFC0001234"
        store.save()


class CashTests(FinanceBase):
    def test_balance_and_deposit(self):
        self.deliver(100)  # 140 cash (100 + 40 delivery)
        self.deliver(600)  # 600 cash
        rows = self.staff.get("/api/admin/cash/").data
        self.assertEqual(len(rows["partners"]), 1)
        row = rows["partners"][0]
        self.assertEqual((D(str(row["collected"])), D(str(row["balance"]))), (D("740"), D("740")))
        r = self.staff.post(f"/api/admin/cash/{self.dp.id}/deposits/", {"amount": "500", "note": "Evening"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(D(str(r.data["balance"])), D("240"))
        self.assertEqual(r.data["deposit"]["recorded_by"], "staff")
        mine = self.d1.get("/api/delivery/summary/").data
        self.assertEqual(D(str(mine["cash_in_hand"])), D("240"))
        hist = self.d1.get("/api/delivery/deposits/").data
        self.assertEqual((D(str(hist["balance"])), len(hist["deposits"])), (D("240"), 1))

    def test_cannot_record_more_than_held(self):
        self.deliver(100)
        r = self.staff.post(f"/api/admin/cash/{self.dp.id}/deposits/", {"amount": "140.01"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(CashDeposit.objects.count(), 0)
        self.assertEqual(self.staff.post(f"/api/admin/cash/{self.dp.id}/deposits/", {"amount": "140"}, format="json").status_code, 201)
        self.assertEqual(self.staff.post(f"/api/admin/cash/{self.dp.id}/deposits/", {"amount": "1"}, format="json").status_code, 400)

    def test_bad_amounts_rejected(self):
        self.deliver(100)
        for amount in ("0", "-5", "abc", "", None, "99999999999"):
            r = self.staff.post(f"/api/admin/cash/{self.dp.id}/deposits/", {"amount": amount}, format="json")
            self.assertEqual(r.status_code, 400, amount)
        self.assertEqual(CashDeposit.objects.count(), 0)

    def test_only_delivery_partners_have_cash_accounts(self):
        self.assertEqual(self.staff.post(f"/api/admin/cash/{self.seller.id}/deposits/", {"amount": "1"}, format="json").status_code, 404)
        self.assertEqual(self.staff.post("/api/admin/cash/99999/deposits/", {"amount": "1"}, format="json").status_code, 404)
        self.assertEqual(self.staff.get(f"/api/admin/cash/{self.alice.id}/deposits/").status_code, 404)

    def test_permissions(self):
        self.deliver(100)
        url = f"/api/admin/cash/{self.dp.id}/deposits/"
        for c in (self.a, self.s, self.d1, self.d2):
            self.assertEqual(c.get("/api/admin/cash/").status_code, 403)
            self.assertEqual(c.post(url, {"amount": "1"}, format="json").status_code, 403)
        self.assertEqual(self.admin.post(url, {"amount": "10"}, format="json").status_code, 201)
        for c in (self.a, self.s, self.staff):
            self.assertEqual(c.get("/api/delivery/deposits/").status_code, 403)

    def test_partners_do_not_see_each_other(self):
        self.deliver(100)
        self.assertEqual(D(str(self.d2.get("/api/delivery/summary/").data["cash_in_hand"])), D("0"))


class PayoutTests(FinanceBase):
    def test_earned_minus_paid(self):
        self.add_bank()
        self.deliver(100)  # seller gets 90
        self.deliver(200)  # seller gets 180
        rows = self.staff.get("/api/admin/payouts/").data["sellers"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(D(str(rows[0]["earned"])), D("270"))
        self.assertEqual(rows[0]["bank"]["account"], "XXXXXXXX9012")
        self.assertNotIn("123456789012", str(rows))
        r = self.admin.post(f"/api/admin/payouts/{self.seller.id}/", {"amount": "200", "reference": "UTR998"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(D(str(r.data["balance"])), D("70"))
        self.assertEqual(r.data["payout"]["paid_by"], "Boss")
        mine = self.s.get("/api/seller/earnings/").data
        self.assertEqual((D(str(mine["paid"])), D(str(mine["balance"]))), (D("200"), D("70")))
        hist = self.s.get("/api/seller/payouts/").data
        self.assertEqual(hist["payouts"][0]["reference"], "UTR998")

    def test_cannot_overpay_or_pay_without_bank(self):
        self.deliver(100)
        url = f"/api/admin/payouts/{self.seller.id}/"
        r = self.admin.post(url, {"amount": "10", "reference": "R1"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("bank details", r.data["detail"])
        self.add_bank()
        self.assertEqual(self.admin.post(url, {"amount": "90.01", "reference": "R1"}, format="json").status_code, 400)
        self.assertEqual(self.admin.post(url, {"amount": "90", "reference": "R1"}, format="json").status_code, 201)
        self.assertEqual(self.admin.post(url, {"amount": "1", "reference": "R2"}, format="json").status_code, 400)
        self.assertEqual(SellerPayout.objects.count(), 1)

    def test_reference_required(self):
        self.add_bank()
        self.deliver(100)
        url = f"/api/admin/payouts/{self.seller.id}/"
        for bad in ({"amount": "10"}, {"amount": "10", "reference": "  "}, {"amount": "10", "reference": "x" * 51}):
            self.assertEqual(self.admin.post(url, bad, format="json").status_code, 400)

    def test_only_admin_can_pay_staff_can_view(self):
        self.add_bank()
        self.deliver(100)
        url = f"/api/admin/payouts/{self.seller.id}/"
        self.assertEqual(self.staff.post(url, {"amount": "10", "reference": "R"}, format="json").status_code, 403)
        self.assertEqual(self.staff.get(url).status_code, 200)
        self.assertEqual(self.staff.get("/api/admin/payouts/").status_code, 200)
        for c in (self.a, self.s, self.d1):
            self.assertEqual(c.get("/api/admin/payouts/").status_code, 403)
            self.assertEqual(c.get(url).status_code, 403)
            self.assertEqual(c.post(url, {"amount": "10", "reference": "R"}, format="json").status_code, 403)

    def test_cancelled_and_undelivered_orders_are_not_owed(self):
        self.add_bank()
        self.packed(price=500)  # packed, not delivered
        self.assertEqual(self.staff.get("/api/admin/payouts/").data["sellers"], [])
        self.assertEqual(D(str(self.s.get("/api/seller/earnings/").data["balance"])), D("0"))

    def test_seller_sees_only_own_payouts(self):
        self.add_bank()
        self.deliver(100)
        self.admin.post(f"/api/admin/payouts/{self.seller.id}/", {"amount": "10", "reference": "R"}, format="json")
        other = login(mk("other@x.com", "seller"))
        self.assertEqual(other.get("/api/seller/payouts/").data["payouts"], [])

    def test_unknown_or_non_seller_404(self):
        self.assertEqual(self.admin.post(f"/api/admin/payouts/{self.alice.id}/", {"amount": "1", "reference": "R"}, format="json").status_code, 404)
        self.assertEqual(self.admin.get("/api/admin/payouts/99999/").status_code, 404)


class ReportTests(FinanceBase):
    def test_report_numbers(self):
        self.deliver(100)
        self.deliver(300)
        self.packed()  # placed today, not delivered
        r = self.staff.get("/api/admin/reports/?days=7")
        self.assertEqual(r.status_code, 200)
        data = r.data
        self.assertEqual(len(data["daily"]), 7)
        self.assertEqual(data["totals"]["delivered"], 2)
        self.assertEqual(D(str(data["totals"]["sales"])), D("400"))
        self.assertEqual(D(str(data["totals"]["commission"])), D("40"))
        self.assertEqual(data["totals"]["placed"], 3)
        today = data["daily"][-1]
        self.assertEqual((today["delivered"], today["placed"]), (2, 3))
        self.assertEqual(data["top_sellers"][0]["name"], "Odisha Crafts")
        self.assertEqual(D(str(data["top_sellers"][0]["sales"])), D("400"))
        self.assertEqual(len(data["top_products"]), 2)
        self.assertEqual(D(str(data["owed"]["cash_with_partners"])), D("480"))  # 140 + 340 (each order pays its own delivery charge)
        self.assertEqual(D(str(data["owed"]["payable_to_sellers"])), D("360"))

    def test_old_deliveries_fall_outside_the_period(self):
        number = self.deliver(100)
        Shipment.objects.filter(number=number).update(delivered_at=timezone.now() - timedelta(days=20))
        self.assertEqual(self.staff.get("/api/admin/reports/?days=7").data["totals"]["delivered"], 0)
        self.assertEqual(self.staff.get("/api/admin/reports/?days=30").data["totals"]["delivered"], 1)

    def test_cancelled_count(self):
        number = self.place((self.product(), 1))["shipments"][0]["number"]
        self.a.post(f"/api/orders/shipments/{number}/cancel/", {}, format="json")
        self.assertEqual(self.staff.get("/api/admin/reports/").data["totals"]["cancelled"], 1)

    def test_days_validation(self):
        for bad in ("0", "366", "-1", "abc", "1.5"):
            self.assertEqual(self.staff.get(f"/api/admin/reports/?days={bad}").status_code, 400, bad)
        self.assertEqual(self.staff.get("/api/admin/reports/?days=365").status_code, 200)

    def test_permissions(self):
        for c in (self.a, self.s, self.d1):
            self.assertEqual(c.get("/api/admin/reports/").status_code, 403)
            self.assertEqual(c.get("/api/admin/reports/export/").status_code, 403)
        self.assertEqual(self.staff.get("/api/admin/reports/export/").status_code, 403)  # export is Admin only
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/admin/reports/").status_code, 401)


class CsvTests(FinanceBase):
    def rows(self):
        r = self.admin.get("/api/admin/reports/export/?days=30")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        self.assertIn("attachment", r["Content-Disposition"])
        return list(csv.reader(io.StringIO(r.content.decode())))

    def test_export_contents(self):
        number = self.deliver(100)
        rows = self.rows()
        self.assertEqual(rows[0][0], "Parcel")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], number)
        self.assertEqual(D(rows[1][4]), D("100"))
        self.assertEqual(D(rows[1][8]), D("140"))

    def test_only_delivered_parcels_exported(self):
        self.packed()
        self.assertEqual(len(self.rows()), 1)

    def test_formula_injection_is_neutralised(self):
        self.deliver(100)
        self.seller.store.store_name = '=HYPERLINK("http://evil.example","x")'
        self.seller.store.save()
        rows = self.rows()
        self.assertTrue(rows[1][3].startswith("'="), rows[1][3])
        from .finance_views import safe_cell
        for evil in ("=1+1", "+1", "-1", "@SUM(A1)", "\tx"):
            self.assertTrue(safe_cell(evil).startswith("'"))
        self.assertEqual(safe_cell("Normal"), "Normal")
        self.assertEqual(safe_cell(None), "")
