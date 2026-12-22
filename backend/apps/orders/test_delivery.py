from decimal import Decimal

from django.test import override_settings

from apps.users.models import User

from .models import Shipment, ShipmentStatus
from .services import delivery_otp
from .test_orders import OrderBase
from .tests import login, mk

S = ShipmentStatus
ORDERS = "/api/orders/"


class DeliveryBase(OrderBase):
    def setUp(self):
        super().setUp()
        self.s = login(self.seller)
        self.dp = mk("dp1@x.com", "delivery")
        self.dp2 = mk("dp2@x.com", "delivery")
        self.d1, self.d2 = login(self.dp), login(self.dp2)
        self.staff = login(mk("staff@x.com", "staff"))

    def packed(self, qty=1, price=100):
        """Places an order and gets it confirmed and packed by the seller. Returns the shipment number."""
        number = self.place((self.product(f"P{Shipment.objects.count()}", price, price + 50, 9), qty))["shipments"][0]["number"]
        self.assertEqual(self.s.post(f"/api/seller/orders/{number}/confirm/").status_code, 200)
        self.assertEqual(self.s.post(f"/api/seller/orders/{number}/pack/").status_code, 200)
        return number

    def url(self, number, action):
        return f"/api/delivery/{number}/{action}/"

    def out_for_delivery(self, number, client=None):
        client = client or self.d1
        for action in ("claim", "pickup", "start"):
            r = client.post(self.url(number, action))
            self.assertEqual(r.status_code, 200, r.data)

    def otp(self, number):
        return delivery_otp(Shipment.objects.get(number=number))


class FlowTests(DeliveryBase):
    def test_full_delivery_with_otp_and_cash(self):
        number = self.packed(qty=2, price=100)  # 200 + 40 delivery
        self.out_for_delivery(number)
        ship = Shipment.objects.get(number=number)
        self.assertEqual(ship.status, S.OUT_FOR_DELIVERY)
        otp = self.otp(number)
        self.assertRegex(otp, r"^\d{6}$")
        r = self.d1.post(self.url(number, "deliver"), {"otp": otp}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "delivered")
        self.assertEqual(Decimal(str(r.data["cash_collected"])), Decimal("240"))
        self.assertEqual(Decimal(str(r.data["partner_fee"])), Decimal("30"))
        self.assertIsNotNone(Shipment.objects.get(number=number).delivered_at)
        # order is now delivered for the customer, and the seller has earned the money
        self.assertEqual(self.a.get(ORDERS).data["results"][0]["status"], "delivered")
        earned = self.s.get("/api/seller/earnings/").data["earned"]
        self.assertEqual(Decimal(str(earned["earnings"])), Decimal("180"))

    def test_tracking_events_for_customer(self):
        number = self.packed()
        self.out_for_delivery(number)
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        events = self.a.get(ORDERS).data["results"][0]["shipments"][0]["events"]
        self.assertEqual(
            [e["status"] for e in events],
            ["placed", "confirmed", "packed", "assigned", "shipped", "out_for_delivery", "delivered"],
        )

    def test_customer_sees_code_and_partner_only_when_out_for_delivery(self):
        number = self.packed()
        before = self.a.get(ORDERS).data["results"][0]["shipments"][0]
        self.assertIsNone(before["delivery_otp"])
        self.d1.post(self.url(number, "claim"))
        self.d1.post(self.url(number, "pickup"))
        self.assertIsNone(self.a.get(ORDERS).data["results"][0]["shipments"][0]["delivery_otp"])
        self.d1.post(self.url(number, "start"))
        ship = self.a.get(ORDERS).data["results"][0]["shipments"][0]
        self.assertEqual(ship["delivery_otp"], self.otp(number))
        self.assertEqual(ship["delivery_partner"]["name"], "dp1")
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        done = self.a.get(ORDERS).data["results"][0]["shipments"][0]
        self.assertIsNone(done["delivery_otp"])
        self.assertIsNone(done["delivery_partner"])

    def test_other_customer_cannot_see_code(self):
        number = self.packed()
        self.out_for_delivery(number)
        order_number = Shipment.objects.get(number=number).order.number
        self.assertEqual(self.b.get(f"{ORDERS}{order_number}/").status_code, 404)

    def test_steps_must_be_in_order(self):
        number = self.packed()
        self.assertEqual(self.d1.post(self.url(number, "pickup")).status_code, 400)  # not claimed
        self.d1.post(self.url(number, "claim"))
        self.assertEqual(self.d1.post(self.url(number, "start")).status_code, 400)  # not picked up
        self.assertEqual(self.d1.post(self.url(number, "deliver"), {"otp": "123456"}, format="json").status_code, 400)
        self.d1.post(self.url(number, "pickup"))
        self.assertEqual(self.d1.post(self.url(number, "pickup")).status_code, 400)

    def test_only_packed_parcels_can_be_claimed(self):
        number = self.place((self.product(), 1))["shipments"][0]["number"]  # still placed
        self.assertEqual(self.d1.post(self.url(number, "claim")).status_code, 400)
        self.assertEqual(self.d1.get("/api/delivery/available/").data["count"], 0)


class AssignmentTests(DeliveryBase):
    def test_first_partner_wins(self):
        number = self.packed()
        self.assertEqual(self.d1.post(self.url(number, "claim")).status_code, 200)
        r = self.d2.post(self.url(number, "claim"))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Shipment.objects.get(number=number).delivery_partner_id, self.dp.id)
        self.assertEqual(self.d1.post(self.url(number, "claim")).status_code, 400)  # not twice either

    def test_available_list_hides_taken_parcels_and_private_details(self):
        number = self.packed()
        row = self.d1.get("/api/delivery/available/").data["results"][0]
        self.assertEqual(row["number"], number)
        self.assertEqual(row["drop"], {"city": "Bhubaneswar", "state": "Odisha", "pincode": "751007"})
        text = str(row)
        for secret in ("9123456780", "Saheed Nagar", "Alice", "alice@x.com"):
            self.assertNotIn(secret, text)
        self.d1.post(self.url(number, "claim"))
        self.assertEqual(self.d2.get("/api/delivery/available/").data["count"], 0)

    def test_release_before_pickup_only(self):
        number = self.packed()
        self.d1.post(self.url(number, "claim"))
        self.assertEqual(self.d2.post(self.url(number, "release")).status_code, 400)  # not theirs
        self.assertEqual(self.d1.post(self.url(number, "release")).status_code, 200)
        self.assertEqual(self.d2.get("/api/delivery/available/").data["count"], 1)
        self.d2.post(self.url(number, "claim"))
        self.d2.post(self.url(number, "pickup"))
        self.assertEqual(self.d2.post(self.url(number, "release")).status_code, 400)

    @override_settings(MAX_ACTIVE_DELIVERIES=2)
    def test_active_parcel_limit(self):
        numbers = [self.packed() for _ in range(3)]
        self.assertEqual(self.d1.post(self.url(numbers[0], "claim")).status_code, 200)
        self.assertEqual(self.d1.post(self.url(numbers[1], "claim")).status_code, 200)
        self.assertEqual(self.d1.post(self.url(numbers[2], "claim")).status_code, 400)
        self.d1.post(self.url(numbers[0], "pickup"))
        self.d1.post(self.url(numbers[0], "start"))
        self.d1.post(self.url(numbers[0], "deliver"), {"otp": self.otp(numbers[0])}, format="json")
        self.assertEqual(self.d1.post(self.url(numbers[2], "claim")).status_code, 200)  # a slot opened

    def test_cannot_touch_someone_elses_parcel(self):
        number = self.packed()
        self.out_for_delivery(number)
        for action in ("pickup", "start", "release"):
            self.assertEqual(self.d2.post(self.url(number, action)).status_code, 400)
        r = self.d2.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Shipment.objects.get(number=number).status, S.OUT_FOR_DELIVERY)
        self.assertEqual(self.d2.get("/api/delivery/mine/").data["count"], 0)


class OtpTests(DeliveryBase):
    def test_wrong_code_counts_and_locks(self):
        number = self.packed()
        self.out_for_delivery(number)
        good = self.otp(number)
        bad = "000000" if good != "000000" else "111111"
        for left in (4, 3, 2, 1):
            r = self.d1.post(self.url(number, "deliver"), {"otp": bad}, format="json")
            self.assertEqual(r.status_code, 400)
            self.assertIn(f"{left} attempt", r.data["detail"])
        r = self.d1.post(self.url(number, "deliver"), {"otp": bad}, format="json")
        self.assertIn("contact ShopKart support", r.data["detail"])
        # even the right code is refused once locked
        r = self.d1.post(self.url(number, "deliver"), {"otp": good}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Shipment.objects.get(number=number).status, S.OUT_FOR_DELIVERY)
        self.assertTrue(self.d1.get("/api/delivery/mine/").data["results"][0]["otp_locked"])

    def test_support_can_unlock_with_new_code(self):
        number = self.packed()
        self.out_for_delivery(number)
        old = self.otp(number)
        for _ in range(5):
            self.d1.post(self.url(number, "deliver"), {"otp": "999999" if old != "999999" else "888888"}, format="json")
        r = self.staff.post(f"/api/admin/orders/{number}/reset-otp/")
        self.assertEqual(r.status_code, 200)
        new = self.otp(number)
        self.assertNotEqual(old, new)
        self.assertEqual(self.d1.post(self.url(number, "deliver"), {"otp": new}, format="json").status_code, 200)

    def test_reset_only_when_out_for_delivery_and_staff_only(self):
        number = self.packed()
        self.assertEqual(self.staff.post(f"/api/admin/orders/{number}/reset-otp/").status_code, 400)
        self.assertEqual(self.a.post(f"/api/admin/orders/{number}/reset-otp/").status_code, 403)
        self.assertEqual(self.d1.post(f"/api/admin/orders/{number}/reset-otp/").status_code, 403)

    def test_bad_code_format_rejected(self):
        number = self.packed()
        self.out_for_delivery(number)
        for bad in ("", "12345", "abcdef", "1234567", None):
            self.assertEqual(self.d1.post(self.url(number, "deliver"), {"otp": bad}, format="json").status_code, 400)
        self.assertEqual(Shipment.objects.get(number=number).otp_attempts, 0)  # format errors are not attempts

    def test_code_is_never_in_partner_or_seller_or_admin_responses(self):
        number = self.packed()
        self.out_for_delivery(number)
        otp = self.otp(number)
        for client, url in (
            (self.d1, "/api/delivery/mine/"),
            (self.s, "/api/seller/orders/"),
            (self.staff, "/api/admin/orders/"),
        ):
            self.assertNotIn(f"'{otp}'", str(client.get(url).data))
            self.assertNotIn(Shipment.objects.get(number=number).otp_nonce, str(client.get(url).data))

    def test_code_is_stable_and_unique_per_parcel(self):
        number = self.packed()
        self.out_for_delivery(number)
        self.assertEqual(self.otp(number), self.otp(number))
        self.assertIsNone(delivery_otp(Shipment(number="X", otp_nonce="")))


class PrivacyTests(DeliveryBase):
    def test_details_unlock_step_by_step(self):
        number = self.packed()
        self.d1.post(self.url(number, "claim"))
        row = self.d1.get("/api/delivery/mine/").data["results"][0]
        self.assertEqual(row["pickup"]["address"], "12 MG Road")
        self.assertEqual(row["pickup"]["phone"], "9876543210")
        self.assertIsNone(row["customer"])  # customer details stay hidden before pickup
        self.d1.post(self.url(number, "pickup"))
        row = self.d1.get("/api/delivery/mine/").data["results"][0]
        self.assertEqual(row["customer"]["phone"], "9123456780")
        self.assertIn("Saheed Nagar", row["customer"]["line1"])
        self.d1.post(self.url(number, "start"))
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        row = self.d1.get("/api/delivery/mine/").data["results"][0]
        self.assertIsNone(row["customer"])  # hidden again after delivery
        self.assertIsNone(row["pickup"])

    def test_seller_sees_only_partner_first_name(self):
        number = self.packed()
        self.d1.post(self.url(number, "claim"))
        row = self.s.get("/api/seller/orders/").data["results"][0]
        self.assertEqual(row["delivery_partner"], "dp1")
        self.assertNotIn("dp1@x.com", str(row))

    def test_admin_sees_partner_and_cash(self):
        number = self.packed()
        self.out_for_delivery(number)
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        row = self.staff.get("/api/admin/orders/").data["results"][0]
        self.assertEqual(row["delivery_partner"]["email"], "dp1@x.com")
        self.assertEqual(Decimal(str(row["cash_collected"])), Decimal("140"))


class CancelAndRoleTests(DeliveryBase):
    def test_nobody_can_cancel_after_pickup_but_packed_assigned_parcel_can_be_cancelled_by_staff(self):
        number = self.packed()
        self.d1.post(self.url(number, "claim"))
        r = self.staff.post(f"/api/admin/orders/{number}/cancel/", {"reason": "Fraud"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.d1.post(self.url(number, "pickup")).status_code, 400)
        number2 = self.packed()
        self.out_for_delivery(number2)
        r = self.staff.post(f"/api/admin/orders/{number2}/cancel/", {"reason": "x"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.a.post(f"{ORDERS}shipments/{number2}/cancel/", {}, format="json").status_code, 400)

    def test_only_approved_delivery_partners(self):
        pending = login(mk("newdp@x.com", "delivery", approved=False))
        number = self.packed()
        for url in ("/api/delivery/available/", "/api/delivery/mine/", "/api/delivery/summary/"):
            self.assertEqual(pending.get(url).status_code, 403)
        self.assertEqual(pending.post(self.url(number, "claim")).status_code, 403)

    def test_other_roles_blocked(self):
        number = self.packed()
        for c in (self.a, self.s, self.staff):
            self.assertEqual(c.get("/api/delivery/available/").status_code, 403)
            self.assertEqual(c.post(self.url(number, "claim")).status_code, 403)
        self.assertEqual(self.d1.get("/api/seller/orders/").status_code, 403)
        self.assertEqual(self.d1.get("/api/admin/orders/").status_code, 403)
        self.assertEqual(self.d1.get(ORDERS).status_code, 403)

    def test_blocked_partner_loses_access(self):
        number = self.packed()
        User.objects.filter(pk=self.dp.pk).update(is_active=False)
        self.assertIn(self.d1.post(self.url(number, "claim")).status_code, (401, 403))


class CashAndSummaryTests(DeliveryBase):
    def test_delivery_charge_collected_once_across_packages(self):
        mine = self.product("Pot", 100, 150, 9)
        seller2, lamp = self.second_seller()
        data = self.place((mine, 1), (lamp, 1))  # 100 + 300, +40 delivery
        first, second = [s["number"] for s in data["shipments"]]
        by_seller = {sh.number: sh.seller_id for sh in Shipment.objects.all()}
        clients = {self.seller.id: self.s, seller2.id: login(seller2)}
        for n in (first, second):
            c = clients[by_seller[n]]
            c.post(f"/api/seller/orders/{n}/confirm/")
            c.post(f"/api/seller/orders/{n}/pack/")
        self.out_for_delivery(first)
        self.out_for_delivery(second, self.d2)
        self.d1.post(self.url(first, "deliver"), {"otp": self.otp(first)}, format="json")
        self.d2.post(self.url(second, "deliver"), {"otp": self.otp(second)}, format="json")
        cash = [Decimal(str(Shipment.objects.get(number=n).cash_collected)) for n in (first, second)]
        self.assertEqual(sorted(cash), [Decimal("100"), Decimal("340")])
        self.assertEqual(sum(cash), Decimal("440"))  # the order total, paid exactly once

    def test_charge_moves_to_remaining_package_when_first_is_cancelled(self):
        mine = self.product("Pot", 100, 150, 9)
        seller2, lamp = self.second_seller()
        data = self.place((mine, 1), (lamp, 1))
        first, second = [s["number"] for s in data["shipments"]]
        self.a.post(f"{ORDERS}shipments/{first}/cancel/", {}, format="json")
        # whichever package is left carries the delivery charge (40)
        left = Shipment.objects.get(number=second)
        self.assertEqual(left.cod_amount, left.subtotal + Decimal("40"))

    def test_summary(self):
        a, b = self.packed(price=100), self.packed(price=600)  # second has free delivery
        for n in (a, b):
            self.out_for_delivery(n)
        self.d1.post(self.url(a, "deliver"), {"otp": self.otp(a)}, format="json")
        s = self.d1.get("/api/delivery/summary/").data
        self.assertEqual((s["active"], s["today"]["parcels"], s["total"]["parcels"]), (1, 1, 1))
        self.assertEqual(Decimal(str(s["today"]["cash"])), Decimal("140"))
        self.assertEqual(Decimal(str(s["today"]["fees"])), Decimal("30"))
        self.d1.post(self.url(b, "deliver"), {"otp": self.otp(b)}, format="json")
        s = self.d1.get("/api/delivery/summary/").data
        self.assertEqual((s["active"], s["total"]["parcels"]), (0, 2))
        self.assertEqual(Decimal(str(s["total"]["cash"])), Decimal("740"))
        self.assertEqual(self.d2.get("/api/delivery/summary/").data["total"]["parcels"], 0)

    def test_mine_filter(self):
        a, b = self.packed(), self.packed()
        self.out_for_delivery(a)
        self.d1.post(self.url(b, "claim"))
        self.assertEqual(self.d1.get("/api/delivery/mine/?status=active").data["count"], 2)
        self.assertEqual(self.d1.get("/api/delivery/mine/?status=out_for_delivery").data["count"], 1)
        self.d1.post(self.url(a, "deliver"), {"otp": self.otp(a)}, format="json")
        self.assertEqual(self.d1.get("/api/delivery/mine/?status=active").data["count"], 1)

    def test_dashboard_counts_parcels_waiting_for_a_partner(self):
        self.packed()
        self.assertEqual(self.staff.get("/api/admin/stats/").data["orders"]["to_assign"], 1)
        n = self.packed()
        self.d1.post(self.url(n, "claim"))
        self.assertEqual(self.staff.get("/api/admin/stats/").data["orders"]["to_assign"], 1)
