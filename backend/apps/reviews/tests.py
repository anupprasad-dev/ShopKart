from decimal import Decimal

from rest_framework.test import APIClient

from apps.orders.models import Shipment
from apps.orders.test_delivery import DeliveryBase
from apps.orders.tests import login, mk
from apps.products.models import Product

from .models import Review


class ReviewBase(DeliveryBase):
    def setUp(self):
        super().setUp()
        self.anon = APIClient()

    def delivered_product(self, client=None):
        """Alice buys a product and it gets delivered. Returns the Product."""
        number = self.packed()
        self.out_for_delivery(number)
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        return Shipment.objects.get(number=number).items.first().product

    def reviews_url(self, product):
        return f"/api/products/{product.slug}/reviews/"

    def write(self, product, rating=5, client=None, **extra):
        return (client or self.a).post(self.reviews_url(product), {"rating": rating, **extra}, format="json")


class WriteTests(ReviewBase):
    def test_buyer_can_review_and_product_rating_updates(self):
        p = self.delivered_product()
        r = self.write(p, 4, title="Nice", comment="Good quality")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["rating"], 4)
        p.refresh_from_db()
        self.assertEqual((p.rating_average, p.rating_count), (Decimal("4.00"), 1))

    def test_must_have_received_the_product(self):
        p = self.product("Unbought")
        self.assertEqual(self.write(p).status_code, 400)  # never bought
        self.add(self.a, p, 1)
        number = self.checkout().data["shipments"][0]["number"]  # bought but not delivered
        self.assertEqual(self.write(p).status_code, 400)
        self.s.post(f"/api/seller/orders/{number}/confirm/")
        self.s.post(f"/api/seller/orders/{number}/pack/")
        self.out_for_delivery(number)
        self.assertEqual(self.write(p).status_code, 400)  # on its way is not enough
        self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        self.assertEqual(self.write(p).status_code, 201)
        self.assertEqual(Review.objects.count(), 1)

    def test_cancelled_order_cannot_be_reviewed(self):
        p = self.product("Cancelled")
        self.add(self.a, p, 1)
        number = self.checkout().data["shipments"][0]["number"]
        self.a.post(f"/api/orders/shipments/{number}/cancel/", {}, format="json")
        self.assertEqual(self.write(p).status_code, 400)

    def test_someone_else_buying_does_not_help(self):
        p = self.delivered_product()
        self.assertEqual(self.write(p, client=self.b).status_code, 400)

    def test_one_review_per_product(self):
        p = self.delivered_product()
        self.assertEqual(self.write(p).status_code, 201)
        r = self.write(p, 1)
        self.assertEqual(r.status_code, 400)
        self.assertIn("already reviewed", r.data["detail"])
        self.assertEqual(Review.objects.count(), 1)

    def test_validation(self):
        p = self.delivered_product()
        for bad in (0, 6, -1, "x", None, 4.5):
            self.assertEqual(self.write(p, bad).status_code, 400, bad)
        self.assertEqual(self.write(p, 5, comment="x" * 1001).status_code, 400)
        self.assertEqual(self.write(p, 5, title="x" * 101).status_code, 400)
        self.assertEqual(Review.objects.count(), 0)

    def test_text_is_cleaned(self):
        p = self.delivered_product()
        self.assertEqual(self.write(p, 5, comment="bad\x00text").status_code, 400)  # null bytes are refused outright
        r = self.write(p, 5, comment="  Great product\x07  ")
        self.assertEqual(r.data["comment"], "Great product")

    def test_rating_only_is_fine(self):
        self.assertEqual(self.write(self.delivered_product(), 3).status_code, 201)

    def test_roles(self):
        p = self.delivered_product()
        self.assertEqual(self.anon.post(self.reviews_url(p), {"rating": 5}, format="json").status_code, 401)
        for c in (self.s, self.staff, self.d1):
            self.assertEqual(c.post(self.reviews_url(p), {"rating": 5}, format="json").status_code, 403)

    def test_write_rate_limit(self):
        p = self.delivered_product()
        codes = [self.write(p, 5).status_code for _ in range(31)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(self.anon.get(self.reviews_url(p)).status_code, 200)  # reading is not limited


class ReadTests(ReviewBase):
    def test_public_list_and_summary_hide_private_data(self):
        p = self.delivered_product()
        self.write(p, 5, title="Great", comment="Loved it")
        r = self.anon.get(self.reviews_url(p))
        self.assertEqual(r.status_code, 200)
        row = r.data["results"][0]
        self.assertEqual(row["reviewer"], "alice")
        text = str(r.data)
        self.assertNotIn("alice@x.com", text)
        self.assertNotIn("customer", row)
        self.assertEqual(r.data["summary"]["count"], 1)
        self.assertEqual(r.data["summary"]["breakdown"], {"5": 1, "4": 0, "3": 0, "2": 0, "1": 0})

    def test_display_name_uses_initial(self):
        from .serializers import display_name
        u = mk("x@x.com")
        u.full_name = "Anup Kumar Prasad"
        self.assertEqual(display_name(u), "Anup P.")
        u.full_name = ""
        self.assertEqual(display_name(u), "ShopKart customer")

    def test_filter_and_order(self):
        p = self.delivered_product()
        self.write(p, 2)
        p2 = self.delivered_product()
        self.write(p2, 5)
        self.assertEqual(self.anon.get(self.reviews_url(p) + "?rating=5").data["count"], 0)
        self.assertEqual(self.anon.get(self.reviews_url(p2) + "?rating=5").data["count"], 1)

    def test_average_over_several_reviewers(self):
        p = self.delivered_product()
        self.write(p, 5)
        # a second buyer
        for _ in range(1):
            from apps.users.models import Address
            addr = Address.objects.create(user=self.bob, full_name="Bob", phone="9123456781", line1="x", city="Puri", state="Odisha", pincode="752001")
            self.add(self.b, p, 1)
            number = self.b.post("/api/orders/", {"address_id": addr.id}, format="json").data["shipments"][0]["number"]
            self.s.post(f"/api/seller/orders/{number}/confirm/")
            self.s.post(f"/api/seller/orders/{number}/pack/")
            self.out_for_delivery(number)
            self.d1.post(self.url(number, "deliver"), {"otp": self.otp(number)}, format="json")
        self.write(p, 2, client=self.b)
        p.refresh_from_db()
        self.assertEqual((p.rating_average, p.rating_count), (Decimal("3.50"), 2))
        listed = self.anon.get("/api/products/").data["results"]
        match = [x for x in listed if x["slug"] == p.slug][0]
        self.assertEqual((Decimal(str(match["rating_average"])), match["rating_count"]), (Decimal("3.5"), 2))

    def test_products_can_be_filtered_and_sorted_by_rating(self):
        good, bad = self.delivered_product(), self.delivered_product()
        self.write(good, 5)
        self.write(bad, 2)
        res = self.anon.get("/api/products/?min_rating=4").data["results"]
        self.assertEqual([x["slug"] for x in res], [good.slug])
        order = [x["slug"] for x in self.anon.get("/api/products/?ordering=-rating_average").data["results"]]
        self.assertEqual(order[:2], [good.slug, bad.slug])

    def test_hidden_product_reviews_are_not_reachable(self):
        p = self.delivered_product()
        self.write(p)
        Product.objects.filter(pk=p.pk).update(status="rejected")
        self.assertEqual(self.anon.get(self.reviews_url(p)).status_code, 404)

    def test_mine(self):
        p = self.delivered_product()
        url = self.reviews_url(p) + "mine/"
        self.assertEqual(self.a.get(url).data, {"can_review": True, "review": None})
        self.assertEqual(self.b.get(url).data, {"can_review": False, "review": None})
        self.write(p, 4)
        mine = self.a.get(url).data
        self.assertFalse(mine["can_review"])
        self.assertEqual(mine["review"]["rating"], 4)
        self.assertEqual(self.anon.get(url).status_code, 401)
        self.assertEqual(self.s.get(url).status_code, 403)


class EditTests(ReviewBase):
    def test_edit_and_delete_update_the_average(self):
        p = self.delivered_product()
        rid = self.write(p, 5).data["id"]
        r = self.a.patch(f"/api/reviews/{rid}/", {"rating": 3, "comment": "OK"}, format="json")
        self.assertEqual((r.status_code, r.data["rating"], r.data["comment"]), (200, 3, "OK"))
        p.refresh_from_db()
        self.assertEqual(p.rating_average, Decimal("3.00"))
        self.assertEqual(self.a.delete(f"/api/reviews/{rid}/").status_code, 204)
        p.refresh_from_db()
        self.assertEqual((p.rating_average, p.rating_count), (Decimal("0.00"), 0))
        self.assertEqual(self.write(p, 4).status_code, 201)  # can write again after deleting

    def test_cannot_touch_someone_elses_review(self):
        p = self.delivered_product()
        rid = self.write(p, 5).data["id"]
        self.assertEqual(self.b.patch(f"/api/reviews/{rid}/", {"rating": 1}, format="json").status_code, 404)
        self.assertEqual(self.b.delete(f"/api/reviews/{rid}/").status_code, 404)
        self.assertEqual(Review.objects.get().rating, 5)
        for c in (self.s, self.staff):
            self.assertEqual(c.patch(f"/api/reviews/{rid}/", {"rating": 1}, format="json").status_code, 403)

    def test_edit_keeps_it_hidden_and_cannot_change_protected_fields(self):
        p = self.delivered_product()
        rid = self.write(p, 5).data["id"]
        self.staff.post(f"/api/admin/reviews/{rid}/hide/", {"reason": "Spam"}, format="json")
        r = self.a.patch(f"/api/reviews/{rid}/", {"rating": 4, "is_visible": True, "seller_reply": "hack", "product": 99}, format="json")
        self.assertEqual(r.status_code, 200)
        review = Review.objects.get()
        self.assertFalse(review.is_visible)
        self.assertEqual((review.seller_reply, review.product_id), ("", p.id))


class SellerTests(ReviewBase):
    def test_seller_sees_and_replies_only_to_own_products(self):
        p = self.delivered_product()
        rid = self.write(p, 4, comment="Fine").data["id"]
        rows = self.s.get("/api/seller/reviews/").data["results"]
        self.assertEqual(len(rows), 1)
        self.assertNotIn("alice@x.com", str(rows))
        r = self.s.post(f"/api/seller/reviews/{rid}/reply/", {"reply": "Thank you!"}, format="json")
        self.assertEqual((r.status_code, r.data["seller_reply"]), (200, "Thank you!"))
        public = self.anon.get(self.reviews_url(p)).data["results"][0]
        self.assertEqual(public["seller_reply"], "Thank you!")
        self.assertEqual(self.s.get("/api/seller/reviews/?replied=false").data["count"], 0)
        self.assertEqual(self.s.get("/api/seller/reviews/?replied=true").data["count"], 1)
        # another seller cannot see or answer it
        other = login(mk("seller2@x.com", "seller"))
        self.assertEqual(other.get("/api/seller/reviews/").data["count"], 0)
        self.assertEqual(other.post(f"/api/seller/reviews/{rid}/reply/", {"reply": "x"}, format="json").status_code, 404)
        self.assertEqual(Review.objects.get().seller_reply, "Thank you!")

    def test_reply_can_be_edited_and_removed_and_must_not_be_empty(self):
        p = self.delivered_product()
        rid = self.write(p).data["id"]
        url = f"/api/seller/reviews/{rid}/reply/"
        for bad in ({}, {"reply": "  "}, {"reply": "x" * 501}):
            self.assertEqual(self.s.post(url, bad, format="json").status_code, 400)
        self.s.post(url, {"reply": "One"}, format="json")
        self.assertEqual(self.s.post(url, {"reply": "Two"}, format="json").data["seller_reply"], "Two")
        self.assertEqual(self.s.delete(url).data["seller_reply"], "")

    def test_other_roles_blocked(self):
        for c in (self.a, self.staff, self.d1):
            self.assertEqual(c.get("/api/seller/reviews/").status_code, 403)
            self.assertEqual(c.post("/api/seller/reviews/1/reply/", {"reply": "x"}, format="json").status_code, 403)


class ModerationTests(ReviewBase):
    def test_hide_removes_from_public_and_average_then_unhide_restores(self):
        p = self.delivered_product()
        rid = self.write(p, 1, comment="Rude words").data["id"]
        url = f"/api/admin/reviews/{rid}/"
        self.assertEqual(self.staff.post(url + "hide/", {}, format="json").status_code, 400)  # reason needed
        r = self.staff.post(url + "hide/", {"reason": "Abusive"}, format="json")
        self.assertEqual((r.status_code, r.data["is_visible"]), (200, False))
        self.assertEqual(self.anon.get(self.reviews_url(p)).data["count"], 0)
        p.refresh_from_db()
        self.assertEqual(p.rating_count, 0)
        mine = self.a.get(self.reviews_url(p) + "mine/").data["review"]
        self.assertEqual((mine["is_visible"], mine["hidden_reason"]), (False, "Abusive"))
        self.assertEqual(self.s.get("/api/seller/reviews/").data["count"], 0)
        self.assertEqual(self.staff.post(url + "unhide/").data["is_visible"], True)
        p.refresh_from_db()
        self.assertEqual((p.rating_count, p.rating_average), (1, Decimal("1.00")))

    def test_admin_list_shows_hidden_and_private_details(self):
        p = self.delivered_product()
        rid = self.write(p, 2).data["id"]
        self.staff.post(f"/api/admin/reviews/{rid}/hide/", {"reason": "Spam"}, format="json")
        rows = self.staff.get("/api/admin/reviews/").data["results"]
        self.assertEqual(rows[0]["customer"]["email"], "alice@x.com")
        self.assertEqual(self.staff.get("/api/admin/reviews/?is_visible=true").data["count"], 0)
        self.assertEqual(self.staff.get("/api/admin/reviews/?is_visible=false").data["count"], 1)
        self.assertEqual(self.staff.get("/api/admin/reviews/?search=alice").data["count"], 1)

    def test_staff_can_remove_a_seller_reply(self):
        p = self.delivered_product()
        rid = self.write(p).data["id"]
        self.s.post(f"/api/seller/reviews/{rid}/reply/", {"reply": "Bad words"}, format="json")
        r = self.staff.delete(f"/api/admin/reviews/{rid}/reply/")
        self.assertEqual(r.data["seller_reply"], "")
        self.assertEqual(self.staff.post(f"/api/admin/reviews/{rid}/reply/").status_code, 405)

    def test_only_staff_and_admin(self):
        p = self.delivered_product()
        rid = self.write(p).data["id"]
        for c in (self.a, self.s, self.d1):
            self.assertEqual(c.get("/api/admin/reviews/").status_code, 403)
            self.assertEqual(c.post(f"/api/admin/reviews/{rid}/hide/", {"reason": "x"}, format="json").status_code, 403)
            self.assertEqual(c.delete(f"/api/admin/reviews/{rid}/reply/").status_code, 403)
        self.assertEqual(Review.objects.get().is_visible, True)


class DatabaseRuleTests(ReviewBase):
    def test_database_rejects_bad_rating_and_duplicates(self):
        from django.db import IntegrityError, transaction
        p = self.delivered_product()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(product=p, customer=self.alice, rating=9)
        Review.objects.create(product=p, customer=self.alice, rating=5)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Review.objects.create(product=p, customer=self.alice, rating=4)
