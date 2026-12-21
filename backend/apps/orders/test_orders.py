import re
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.products.models import Product
from apps.sellers.testing import make_store
from apps.users.models import Address, User

from .models import Order, Shipment, ShipmentStatus
from .tests import PASSWORD, Base, login, mk

ORDERS = "/api/orders/"
S = ShipmentStatus


class OrderBase(Base):
    def setUp(self):
        super().setUp()
        self.addr = Address.objects.create(
            user=self.alice, full_name="Alice Das", phone="9123456780", line1="Plot 5, Saheed Nagar",
            landmark="Near temple", city="Bhubaneswar", state="Odisha", pincode="751007", is_default=True,
        )

    def checkout(self, client=None, address=None):
        client = client or self.a
        return client.post(ORDERS, {"address_id": (address or self.addr).id}, format="json")

    def place(self, *products_and_qty):
        for product, qty in products_and_qty:
            self.add(self.a, product, qty)
        r = self.checkout()
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def second_seller(self, percent=None):
        seller = mk("seller2@x.com", "seller")
        store = make_store(seller, store_name="Second Store")
        if percent is not None:
            store.commission_percent = percent
            store.save()
        p = Product.objects.create(seller=seller, category=self.cat, name="Lamp", description="d",
                                   price=300, mrp=400, stock=5, status="approved")
        return seller, p


class PlaceOrderTests(OrderBase):
    def test_places_cod_order_and_clears_cart(self):
        p1, p2 = self.product("Pot", 100, 150, 5), self.product("Mug", 50, 80, 3)
        data = self.place((p1, 2), (p2, 1))
        self.assertTrue(re.fullmatch(r"SK\d{12}", data["number"]), data["number"])
        self.assertEqual(data["payment_method"], "cod")
        self.assertEqual(data["status"], "processing")
        self.assertEqual(Decimal(data["subtotal"]), Decimal("250"))
        self.assertEqual(Decimal(data["delivery_charge"]), Decimal("40"))  # under the free-delivery limit
        self.assertEqual(Decimal(data["total"]), Decimal("290"))
        self.assertEqual(Decimal(data["payable_amount"]), Decimal("290"))
        self.assertEqual(data["item_count"], 3)
        self.assertEqual(len(data["shipments"]), 1)
        self.assertEqual(data["shipments"][0]["status"], "placed")
        self.assertEqual(self.a.get("/api/cart/").data["items"], [])

    def test_stock_goes_down(self):
        p = self.product("Pot", 100, 150, 5)
        self.place((p, 2))
        p.refresh_from_db()
        self.assertEqual(p.stock, 3)

    def test_free_delivery_at_or_above_limit(self):
        p = self.product("Big", 500, 600, 5)
        data = self.place((p, 1))
        self.assertEqual(Decimal(data["delivery_charge"]), Decimal("0"))
        self.assertEqual(Decimal(data["total"]), Decimal("500"))

    def test_cart_shows_delivery_and_total(self):
        self.add(self.a, self.product("Pot", 100, 150, 5), 1)
        cart = self.a.get("/api/cart/").data
        self.assertEqual(Decimal(cart["delivery_charge"]), Decimal("40"))
        self.assertEqual(Decimal(cart["total"]), Decimal("140"))
        self.assertEqual(cart["free_delivery_above"], 500)

    def test_order_copies_address_and_price(self):
        p = self.product("Pot", 100, 150, 5)
        data = self.place((p, 1))
        # later edits never change an old order
        self.addr.line1 = "Somewhere else"
        self.addr.save()
        p.price, p.mrp = 999, 1500
        p.name = "Renamed"
        p.save()
        again = self.a.get(f"{ORDERS}{data['number']}/").data
        self.assertEqual(again["address"]["line1"], "Plot 5, Saheed Nagar")
        item = again["shipments"][0]["items"][0]
        self.assertEqual(item["product_name"], "Pot")
        self.assertEqual(Decimal(item["price"]), Decimal("100"))
        self.assertTrue(item["image"])
        self.addr.delete()  # deleting the saved address does not break the order
        self.assertEqual(self.a.get(f"{ORDERS}{data['number']}/").status_code, 200)

    def test_empty_cart_rejected(self):
        r = self.checkout()
        self.assertEqual(r.status_code, 400)
        self.assertIn("empty", r.data["detail"])

    def test_address_must_be_own(self):
        bobs = Address.objects.create(user=self.bob, full_name="Bob", phone="9123456781", line1="x",
                                      city="Puri", state="Odisha", pincode="752001")
        self.add(self.a, self.product(), 1)
        self.assertEqual(self.checkout(address=bobs).status_code, 400)
        self.assertEqual(self.a.post(ORDERS, {"address_id": 99999}, format="json").status_code, 400)
        self.assertEqual(self.a.post(ORDERS, {}, format="json").status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_cod_limit(self):
        p = self.product("Gold", 60000, 70000, 5)
        self.add(self.a, p, 1)
        r = self.checkout()
        self.assertEqual(r.status_code, 400)
        self.assertIn("Cash on delivery", r.data["detail"])
        p.refresh_from_db()
        self.assertEqual(p.stock, 5)
        self.assertEqual(self.a.get("/api/cart/").data["item_count"], 1)  # cart is kept

    def test_stock_shortage_blocks_everything(self):
        ok, low = self.product("Pot", 100, 150, 5), self.product("Mug", 50, 80, 3)
        self.add(self.a, ok, 2)
        self.add(self.a, low, 3)
        Product.objects.filter(pk=low.pk).update(stock=1)  # someone else bought most of it
        r = self.checkout()
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["issues"][0]["product"], "Mug")
        ok.refresh_from_db()
        self.assertEqual(ok.stock, 5)  # nothing was taken
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.a.get("/api/cart/").data["item_count"], 5)

    def test_unavailable_product_blocks_checkout(self):
        p = self.product()
        self.add(self.a, p, 1)
        Product.objects.filter(pk=p.pk).update(status="rejected")
        r = self.checkout()
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.data["issues"])

    def test_second_click_does_not_create_second_order(self):
        self.add(self.a, self.product(), 1)
        self.assertEqual(self.checkout().status_code, 201)
        self.assertEqual(self.checkout().status_code, 400)
        self.assertEqual(Order.objects.count(), 1)

    def test_numbers_are_unique(self):
        for _ in range(3):
            self.add(self.a, self.product(), 1)
            self.checkout()
        self.assertEqual(len({o.number for o in Order.objects.all()}), 3)

    def test_checkout_is_rate_limited(self):
        for _ in range(10):
            self.checkout()
        self.assertEqual(self.checkout().status_code, 429)
        self.assertEqual(self.a.get(ORDERS).status_code, 200)  # viewing is not limited

    def test_login_and_role_required(self):
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().post(ORDERS, {"address_id": 1}, format="json").status_code, 401)
        for user in (self.seller, mk("staff@x.com", "staff")):
            c = login(user)
            self.assertEqual(c.post(ORDERS, {"address_id": 1}, format="json").status_code, 403)
            self.assertEqual(c.get(ORDERS).status_code, 403)


class MultiSellerTests(OrderBase):
    def test_one_shipment_per_seller_with_commission(self):
        mine = self.product("Pot", 100, 150, 5)
        seller2, lamp = self.second_seller(percent=Decimal("20"))
        data = self.place((mine, 1), (lamp, 2))
        self.assertEqual(len(data["shipments"]), 2)
        ships = {s.seller_id: s for s in Shipment.objects.all()}
        s1, s2 = ships[self.seller.id], ships[seller2.id]
        self.assertEqual((s1.subtotal, s1.commission_amount, s1.seller_amount), (Decimal("100.00"), Decimal("10.00"), Decimal("90.00")))
        self.assertEqual((s2.subtotal, s2.commission_amount, s2.seller_amount), (Decimal("600.00"), Decimal("120.00"), Decimal("480.00")))
        self.assertEqual(s2.commission_percent, Decimal("20.00"))
        self.assertEqual(Decimal(data["subtotal"]), Decimal("700"))
        self.assertEqual(Decimal(data["delivery_charge"]), Decimal("0"))
        self.assertEqual(sorted(s.number for s in Shipment.objects.all()), [f"{data['number']}-1", f"{data['number']}-2"])

    def test_commission_is_frozen_at_purchase(self):
        p = self.product("Pot", 100, 150, 5)
        self.place((p, 1))
        store = self.seller.store
        store.commission_percent = Decimal("30")
        store.save()
        self.assertEqual(Shipment.objects.get().commission_percent, Decimal("10.00"))

    def test_partial_cancel_keeps_delivery_charge_until_all_gone(self):
        mine = self.product("Pot", 100, 150, 5)
        seller2, lamp = self.second_seller()
        data = self.place((mine, 1), (lamp, 1))  # 400, under 500 -> +40 delivery
        self.assertEqual(Decimal(data["total"]), Decimal("440"))
        first, second = data["shipments"]
        r = self.a.post(f"{ORDERS}shipments/{first['number']}/cancel/", {}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "processing")
        self.assertEqual(Decimal(r.data["payable_amount"]), Decimal(second["subtotal"]) + 40)
        r = self.a.post(f"{ORDERS}shipments/{second['number']}/cancel/", {}, format="json")
        self.assertEqual(r.data["status"], "cancelled")
        self.assertEqual(Decimal(r.data["payable_amount"]), Decimal("0"))


class CustomerOrderTests(OrderBase):
    def test_only_own_orders(self):
        data = self.place((self.product(), 1))
        self.assertEqual(self.b.get(f"{ORDERS}{data['number']}/").status_code, 404)
        self.assertEqual(self.b.get(ORDERS).data["count"], 0)
        self.assertEqual(self.a.get(ORDERS).data["count"], 1)
        r = self.b.post(f"{ORDERS}shipments/{data['shipments'][0]['number']}/cancel/", {}, format="json")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(Shipment.objects.get().status, S.PLACED)

    def test_cancel_puts_stock_back(self):
        p = self.product("Pot", 100, 150, 5)
        data = self.place((p, 3))
        number = data["shipments"][0]["number"]
        r = self.a.post(f"{ORDERS}shipments/{number}/cancel/", {"reason": "Changed my mind"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "cancelled")
        ship = r.data["shipments"][0]
        self.assertEqual(ship["status"], "cancelled")
        self.assertEqual(ship["cancelled_by_role"], "customer")
        self.assertFalse(ship["can_cancel"])
        p.refresh_from_db()
        self.assertEqual(p.stock, 5)

    def test_cancel_twice_does_not_restock_twice(self):
        p = self.product("Pot", 100, 150, 5)
        number = self.place((p, 2))["shipments"][0]["number"]
        url = f"{ORDERS}shipments/{number}/cancel/"
        self.assertEqual(self.a.post(url, {}, format="json").status_code, 200)
        self.assertEqual(self.a.post(url, {}, format="json").status_code, 400)
        p.refresh_from_db()
        self.assertEqual(p.stock, 5)

    def test_customer_cannot_cancel_packed(self):
        number = self.place((self.product(), 1))["shipments"][0]["number"]
        Shipment.objects.update(status=S.PACKED)
        r = self.a.post(f"{ORDERS}shipments/{number}/cancel/", {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Shipment.objects.get().status, S.PACKED)

    def test_cancelled_deleted_product_still_listed(self):
        p = self.product()
        data = self.place((p, 1))
        p.delete()
        r = self.a.get(f"{ORDERS}{data['number']}/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["shipments"][0]["items"][0]["product_slug"])
        self.assertEqual(r.data["shipments"][0]["items"][0]["product_name"], "Pot")

    def test_shows_store_name(self):
        data = self.place((self.product(), 1))
        self.assertEqual(data["shipments"][0]["store"]["name"], "Odisha Crafts")


class SellerOrderTests(OrderBase):
    def setUp(self):
        super().setUp()
        self.s = login(self.seller)

    def test_sees_only_own_shipments_without_private_details(self):
        mine = self.product("Pot", 100, 150, 5)
        seller2, lamp = self.second_seller()
        self.place((mine, 1), (lamp, 1))
        r = self.s.get("/api/seller/orders/")
        self.assertEqual(r.data["count"], 1)
        row = r.data["results"][0]
        self.assertEqual(row["items"][0]["product_name"], "Pot")
        self.assertEqual(row["customer"], {"name": "Alice Das", "city": "Bhubaneswar", "state": "Odisha", "pincode": "751007"})
        text = str(row)
        for secret in ("9123456780", "Saheed Nagar", "alice@x.com", "Near temple"):
            self.assertNotIn(secret, text)
        other = Shipment.objects.get(seller=seller2)
        self.assertEqual(self.s.get(f"/api/seller/orders/{other.number}/").status_code, 404)
        for action in ("confirm", "pack", "cancel"):
            self.assertEqual(self.s.post(f"/api/seller/orders/{other.number}/{action}/", {"reason": "x"}, format="json").status_code, 404)
        other.refresh_from_db()
        self.assertEqual(other.status, S.PLACED)

    def test_confirm_then_pack(self):
        number = self.place((self.product(), 1))["shipments"][0]["number"]
        base = f"/api/seller/orders/{number}/"
        self.assertEqual(self.s.post(base + "pack/").status_code, 400)  # cannot skip confirm
        r = self.s.post(base + "confirm/")
        self.assertEqual((r.status_code, r.data["status"]), (200, "confirmed"))
        self.assertIsNotNone(r.data["confirmed_at"])
        self.assertEqual(self.s.post(base + "confirm/").status_code, 400)  # cannot confirm twice
        r = self.s.post(base + "pack/")
        self.assertEqual((r.status_code, r.data["status"]), (200, "packed"))
        self.assertFalse(r.data["can_cancel"])
        self.assertEqual(self.s.post(base + "cancel/", {"reason": "late"}, format="json").status_code, 400)

    def test_seller_cancel_needs_reason_and_restocks(self):
        p = self.product("Pot", 100, 150, 5)
        number = self.place((p, 2))["shipments"][0]["number"]
        url = f"/api/seller/orders/{number}/cancel/"
        self.assertEqual(self.s.post(url, {}, format="json").status_code, 400)
        self.assertEqual(self.s.post(url, {"reason": "  "}, format="json").status_code, 400)
        r = self.s.post(url, {"reason": "Out of material"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["cancelled_by_role"], "seller")
        self.assertEqual(r.data["cancel_reason"], "Out of material")
        p.refresh_from_db()
        self.assertEqual(p.stock, 5)
        # the customer sees the reason
        mine = self.a.get(ORDERS).data["results"][0]["shipments"][0]
        self.assertEqual(mine["cancel_reason"], "Out of material")

    def test_filter_by_status(self):
        self.place((self.product(), 1))
        self.assertEqual(self.s.get("/api/seller/orders/?status=placed").data["count"], 1)
        self.assertEqual(self.s.get("/api/seller/orders/?status=packed").data["count"], 0)

    def test_other_roles_blocked(self):
        for c in (self.a, login(mk("staff@x.com", "staff")), login(mk("dp@x.com", "delivery"))):
            self.assertEqual(c.get("/api/seller/orders/").status_code, 403)
            self.assertEqual(c.get("/api/seller/earnings/").status_code, 403)

    def test_unapproved_seller_blocked(self):
        pending = mk("new@x.com", "seller", approved=False)
        self.assertEqual(login(pending).get("/api/seller/orders/").status_code, 403)

    def test_earnings(self):
        self.place((self.product("Pot", 100, 150, 9), 4))  # 400, commission 40, seller 360
        zero = self.s.get("/api/seller/earnings/").data
        self.assertEqual(zero["earned"]["orders"], 0)
        self.assertEqual(Decimal(str(zero["pending"]["earnings"])), Decimal("360"))
        self.assertEqual(Decimal(str(zero["pending"]["commission"])), Decimal("40"))
        Shipment.objects.update(status=S.DELIVERED, delivered_at=timezone.now())
        done = self.s.get("/api/seller/earnings/").data
        self.assertEqual(done["earned"]["orders"], 1)
        self.assertEqual(Decimal(str(done["earned"]["earnings"])), Decimal("360"))
        self.assertEqual(done["pending"]["orders"], 0)

    def test_earnings_ignore_cancelled_and_other_sellers(self):
        mine = self.product("Pot", 100, 150, 5)
        seller2, lamp = self.second_seller()
        data = self.place((mine, 1), (lamp, 1))
        Shipment.objects.update(status=S.DELIVERED)
        Shipment.objects.filter(seller=self.seller).update(status=S.CANCELLED)
        e = self.s.get("/api/seller/earnings/").data
        self.assertEqual(e["earned"]["orders"], 0)
        self.assertEqual(e["cancelled"]["orders"], 1)
        self.assertEqual(data["shipments"][0]["status"], "placed")


class AdminOrderTests(OrderBase):
    def setUp(self):
        super().setUp()
        self.staff = login(mk("staff@x.com", "staff"))

    def test_staff_sees_everything(self):
        self.place((self.product(), 1))
        r = self.staff.get("/api/admin/orders/")
        self.assertEqual(r.data["count"], 1)
        row = r.data["results"][0]
        self.assertEqual(row["address"]["phone"], "9123456780")
        self.assertEqual(row["customer"]["email"], "alice@x.com")
        self.assertEqual(row["seller"]["store"]["name"], "Odisha Crafts")

    def test_search_and_filter(self):
        data = self.place((self.product(), 1))
        self.assertEqual(self.staff.get(f"/api/admin/orders/?search={data['number']}").data["count"], 1)
        self.assertEqual(self.staff.get("/api/admin/orders/?search=nobody").data["count"], 0)
        self.assertEqual(self.staff.get("/api/admin/orders/?status=cancelled").data["count"], 0)

    def test_staff_can_cancel_packed_but_needs_reason(self):
        p = self.product("Pot", 100, 150, 5)
        number = self.place((p, 2))["shipments"][0]["number"]
        Shipment.objects.update(status=S.PACKED)
        url = f"/api/admin/orders/{number}/cancel/"
        self.assertEqual(self.staff.post(url, {}, format="json").status_code, 400)
        r = self.staff.post(url, {"reason": "Address is fake"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["cancelled_by_role"], "staff")
        p.refresh_from_db()
        self.assertEqual(p.stock, 5)

    def test_cannot_cancel_after_shipping(self):
        number = self.place((self.product(), 1))["shipments"][0]["number"]
        Shipment.objects.update(status=S.SHIPPED)
        r = self.staff.post(f"/api/admin/orders/{number}/cancel/", {"reason": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_customers_and_sellers_blocked(self):
        self.place((self.product(), 1))
        for c in (self.a, login(self.seller)):
            self.assertEqual(c.get("/api/admin/orders/").status_code, 403)

    def test_dashboard_numbers(self):
        self.place((self.product("Pot", 100, 150, 9), 2))
        stats = self.staff.get("/api/admin/stats/").data["orders"]
        self.assertEqual(stats["to_confirm"], 1)
        Shipment.objects.update(status=S.DELIVERED)
        stats = self.staff.get("/api/admin/stats/").data["orders"]
        self.assertEqual((stats["delivered"], stats["to_confirm"]), (1, 0))
        self.assertEqual(Decimal(str(stats["sales"])), Decimal("200"))
        self.assertEqual(Decimal(str(stats["commission"])), Decimal("20"))


class OrderRulesTests(OrderBase):
    def test_database_rejects_wrong_money_split(self):
        self.place((self.product(), 1))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Shipment.objects.update(seller_amount=Decimal("1.00"))

    def test_customer_with_orders_cannot_be_deleted(self):
        from django.db.models import ProtectedError
        self.place((self.product(), 1))
        with self.assertRaises(ProtectedError):
            self.alice.delete()
