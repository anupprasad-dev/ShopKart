import io
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from apps.products.models import Category, Product, ProductImage, WishlistItem
from apps.sellers.testing import make_store
from apps.users.models import Address, User

PASSWORD = "Sh0pKart#2026"
CART = "/api/cart/"
ITEMS = "/api/cart/items/"
ADDRESSES = "/api/addresses/"
WISHLIST = "/api/wishlist/"


def mk(email, role="customer", approved=True):
    return User.objects.create_user(
        email, PASSWORD, full_name=email.split("@")[0], role=role, is_approved=approved, phone="9876543210"
    )


def login(user):
    c = APIClient()
    r = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return c


def png():
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), "red").save(buf, "PNG")
    return SimpleUploadedFile("p.png", buf.getvalue(), content_type="image/png")


class Base(APITestCase):
    def setUp(self):
        cache.clear()
        self.seller = mk("seller@x.com", "seller")
        make_store(self.seller, store_name="Odisha Crafts")
        self.cat = Category.objects.create(name="Misc")
        self.alice = mk("alice@x.com")
        self.bob = mk("bob@x.com")
        self.a = login(self.alice)
        self.b = login(self.bob)

    def product(self, name="Pot", price=100, mrp=150, stock=5, **over):
        p = Product.objects.create(seller=self.seller, category=self.cat, name=name, description="d",
                                   price=price, mrp=mrp, stock=stock, status="approved", **over)
        ProductImage.objects.create(product=p, image=png(), is_primary=True)
        return p

    def add(self, client, product, quantity=1):
        return client.post(ITEMS, {"product_id": product.id, "quantity": quantity}, format="json")


class RoleTests(Base):
    def test_only_customers_can_use_cart_wishlist_and_addresses(self):
        p = self.product()
        others = [self.seller, mk("staff@x.com", "staff"), User.objects.create_superuser("adm@x.com", PASSWORD, full_name="A")]
        for user in others:
            c = login(user)
            self.assertEqual(c.get(CART).status_code, 403, user.role)
            self.assertEqual(c.post(ITEMS, {"product_id": p.id}, format="json").status_code, 403)
            self.assertEqual(c.get(WISHLIST).status_code, 403)
            self.assertEqual(c.get(ADDRESSES).status_code, 403)

    def test_anonymous_is_rejected(self):
        for url in (CART, WISHLIST, ADDRESSES, WISHLIST + "ids/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)


class CartTests(Base):
    def test_empty_cart(self):
        r = self.a.get(CART)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["items"], [])
        self.assertEqual(r.data["item_count"], 0)
        self.assertEqual(r.data["subtotal"], 0)

    def test_add_then_add_again_increases_quantity(self):
        p = self.product()
        r = self.add(self.a, p, 2)
        self.assertEqual(r.status_code, 201)
        r = self.add(self.a, p, 1)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["items"]), 1)
        self.assertEqual(r.data["items"][0]["quantity"], 3)
        self.assertEqual(r.data["item_count"], 3)

    def test_totals_prices_and_store(self):
        p1, p2 = self.product("A", 100, 150), self.product("B", 250, 300)
        self.add(self.a, p1, 2)
        r = self.add(self.a, p2, 1)
        self.assertEqual(Decimal(str(r.data["subtotal"])), Decimal("450"))
        self.assertEqual(Decimal(str(r.data["total_mrp"])), Decimal("600"))
        self.assertEqual(Decimal(str(r.data["discount"])), Decimal("150"))
        row = next(i for i in r.data["items"] if i["product"]["id"] == p1.id)
        self.assertEqual(Decimal(str(row["line_total"])), Decimal("200"))
        self.assertEqual(row["product"]["store"]["name"], "Odisha Crafts")
        self.assertTrue(row["available"])

    def test_price_is_read_live_so_a_cart_never_holds_an_old_price(self):
        p = self.product(price=100)
        self.add(self.a, p, 1)
        Product.objects.filter(pk=p.pk).update(price=80)
        self.assertEqual(Decimal(str(self.a.get(CART).data["subtotal"])), Decimal("80"))

    def test_cannot_exceed_stock_or_max_quantity(self):
        p = self.product(stock=3)
        self.assertEqual(self.add(self.a, p, 4).status_code, 400)
        self.assertEqual(self.add(self.a, p, 3).status_code, 201)
        r = self.add(self.a, p, 1)  # would make 4 of 3
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["detail"], "Only 3 left in stock.")
        big = self.product("Big", stock=100)
        r = self.add(self.a, big, 11)
        self.assertEqual(r.status_code, 400)
        self.assertIn("at most 10", r.data["detail"])

    def test_out_of_stock_and_unavailable_products_cannot_be_added(self):
        def make(name, seller=None, **over):
            fields = dict(seller=seller or self.seller, category=self.cat, name=name, description="d",
                          price=1, mrp=2, stock=5, status="approved")
            fields.update(over)
            return Product.objects.create(**fields)

        unapproved_seller = mk("unapproved@x.com", "seller", approved=False)
        blocked_seller = mk("blocked@x.com", "seller")
        User.objects.filter(pk=blocked_seller.pk).update(is_active=False)
        cases = {
            "sold out": make("Zero", stock=0),
            "pending review": make("Pending", status="pending"),
            "rejected": make("Rejected", status="rejected"),
            "hidden by seller": make("Hidden", is_active=False),
            "seller not approved": make("Theirs", seller=unapproved_seller),
            "seller blocked": make("Blocked", seller=blocked_seller),
        }
        for label, product in cases.items():
            self.assertEqual(self.add(self.a, product).status_code, 400, label)
        r = self.a.post(ITEMS, {"product_id": 99999}, format="json")  # unknown product
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.a.get(CART).data["items"], [])

    def test_invalid_input(self):
        for body in ({}, {"product_id": "x"}, {"product_id": 1, "quantity": 0}, {"product_id": 1, "quantity": -2}):
            self.assertEqual(self.a.post(ITEMS, body, format="json").status_code, 400, body)

    def test_update_quantity_and_remove(self):
        p = self.product(stock=5)
        item_id = self.add(self.a, p, 1).data["items"][0]["id"]
        r = self.a.patch(f"{ITEMS}{item_id}/", {"quantity": 4}, format="json")
        self.assertEqual(r.data["items"][0]["quantity"], 4)
        self.assertEqual(self.a.patch(f"{ITEMS}{item_id}/", {"quantity": 6}, format="json").status_code, 400)
        self.assertEqual(self.a.patch(f"{ITEMS}{item_id}/", {"quantity": 0}, format="json").status_code, 400)
        r = self.a.delete(f"{ITEMS}{item_id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["items"], [])

    def test_customers_cannot_touch_each_others_carts(self):
        p = self.product()
        item_id = self.add(self.a, p).data["items"][0]["id"]
        self.assertEqual(self.b.patch(f"{ITEMS}{item_id}/", {"quantity": 2}, format="json").status_code, 404)
        self.assertEqual(self.b.delete(f"{ITEMS}{item_id}/").status_code, 404)
        self.assertEqual(self.b.get(CART).data["items"], [])
        self.assertEqual(self.a.get(CART).data["item_count"], 1)

    def test_clear_cart(self):
        self.add(self.a, self.product("A"))
        self.add(self.a, self.product("B"))
        r = self.a.delete(CART)
        self.assertEqual(r.data["items"], [])
        self.assertEqual(self.b.get(CART).status_code, 200)

    def test_cart_item_limit(self):
        with self.settings(MAX_CART_ITEMS=2):
            self.assertEqual(self.add(self.a, self.product("A")).status_code, 201)
            self.assertEqual(self.add(self.a, self.product("B")).status_code, 201)
            self.assertEqual(self.add(self.a, self.product("C")).status_code, 400)

    def test_lines_that_became_unavailable_are_flagged_and_left_out_of_the_total(self):
        ok, low, gone, soldout = (self.product("Ok", 100), self.product("Low", 50, stock=5),
                                  self.product("Gone", 70), self.product("Soldout", 30))
        for p in (ok, low, gone, soldout):
            self.add(self.a, p, 3 if p is low else 1)
        Product.objects.filter(pk=low.pk).update(stock=2)       # fewer than the 3 in the cart
        Product.objects.filter(pk=gone.pk).update(is_active=False)  # seller hid it
        Product.objects.filter(pk=soldout.pk).update(stock=0)
        r = self.a.get(CART)
        rows = {i["product"]["name"]: i for i in r.data["items"]}
        self.assertTrue(rows["Ok"]["available"])
        self.assertEqual(rows["Low"]["issue"], "Only 2 left in stock.")
        self.assertEqual(rows["Gone"]["issue"], "This product is no longer available.")
        self.assertEqual(rows["Soldout"]["issue"], "Out of stock.")
        self.assertEqual(r.data["unavailable_count"], 3)
        self.assertEqual(Decimal(str(r.data["subtotal"])), Decimal("100"))  # only the "Ok" line counts
        # the customer can still lower the quantity of the short-stock line
        r = self.a.patch(f"{ITEMS}{rows['Low']['id']}/", {"quantity": 2}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_unapproved_or_blocked_seller_products_show_as_unavailable(self):
        p = self.product()
        self.add(self.a, p)
        User.objects.filter(pk=self.seller.pk).update(is_active=False)
        row = self.a.get(CART).data["items"][0]
        self.assertFalse(row["available"])


class AddressTests(Base):
    BODY = {"full_name": "Alice  Rout", "phone": "9876543210", "line1": "12 MG Road", "city": "Cuttack",
            "state": "Odisha", "pincode": "753001", "address_type": "home"}

    def post(self, client=None, **over):
        return (client or self.a).post(ADDRESSES, {**self.BODY, **over}, format="json")

    def test_first_address_becomes_default_and_values_are_tidied(self):
        r = self.post()
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["is_default"])
        self.assertEqual(r.data["full_name"], "Alice Rout")

    def test_new_default_replaces_the_old_one(self):
        first = self.post().data
        second = self.post(line1="Another street", is_default=True).data
        self.assertTrue(second["is_default"])
        rows = self.a.get(ADDRESSES).data
        self.assertEqual([r["id"] for r in rows if r["is_default"]], [second["id"]])
        self.assertEqual(rows[0]["id"], second["id"])  # default is listed first
        # a non-default address does not take over
        third = self.post(line1="Third").data
        self.assertFalse(third["is_default"])
        self.assertNotEqual(first["id"], third["id"])

    def test_patch_to_make_default_and_cannot_unset_the_only_default(self):
        a1, a2 = self.post().data, self.post(line1="Second").data
        r = self.a.patch(f"{ADDRESSES}{a2['id']}/", {"is_default": True}, format="json")
        self.assertTrue(r.data["is_default"])
        self.assertEqual(Address.objects.filter(user=self.alice, is_default=True).count(), 1)
        self.assertEqual(self.a.patch(f"{ADDRESSES}{a2['id']}/", {"is_default": False}, format="json").status_code, 400)
        self.assertFalse(Address.objects.get(pk=a1["id"]).is_default)

    def test_deleting_the_default_promotes_another(self):
        a1, a2 = self.post().data, self.post(line1="Second").data
        self.assertEqual(self.a.delete(f"{ADDRESSES}{a1['id']}/").status_code, 204)
        self.assertTrue(Address.objects.get(pk=a2["id"]).is_default)
        self.assertEqual(self.a.delete(f"{ADDRESSES}{a2['id']}/").status_code, 204)
        self.assertEqual(Address.objects.count(), 0)

    def test_edit_address(self):
        a = self.post().data
        r = self.a.patch(f"{ADDRESSES}{a['id']}/", {"city": "Puri", "address_type": "work"}, format="json")
        self.assertEqual((r.data["city"], r.data["address_type"]), ("Puri", "work"))

    def test_validation(self):
        for over in ({"pincode": "12345"}, {"pincode": "012345"}, {"state": "Narnia"}, {"phone": "12345"},
                     {"address_type": "castle"}, {"line1": ""}, {"city": ""}, {"full_name": ""}):
            self.assertEqual(self.post(**over).status_code, 400, over)

    def test_address_limit(self):
        with self.settings(MAX_ADDRESSES=2):
            self.assertEqual(self.post().status_code, 201)
            self.assertEqual(self.post().status_code, 201)
            r = self.post()
            self.assertEqual(r.status_code, 400)
            self.assertIn("at most 2", r.data["detail"])
            # another customer is not affected
            self.assertEqual(self.post(client=self.b).status_code, 201)

    def test_customers_only_see_and_change_their_own_addresses(self):
        mine = self.post().data
        self.assertEqual(self.b.get(ADDRESSES).data, [])
        self.assertEqual(self.b.get(f"{ADDRESSES}{mine['id']}/").status_code, 404)
        self.assertEqual(self.b.patch(f"{ADDRESSES}{mine['id']}/", {"city": "Hacked"}, format="json").status_code, 404)
        self.assertEqual(self.b.delete(f"{ADDRESSES}{mine['id']}/").status_code, 404)
        self.assertEqual(Address.objects.get(pk=mine["id"]).city, "Cuttack")

    def test_user_and_default_cannot_be_forced_through_the_payload(self):
        r = self.post(user=self.bob.id, id=9999)
        self.assertEqual(Address.objects.get(pk=r.data["id"]).user, self.alice)
        self.assertNotEqual(r.data["id"], 9999)


class WishlistTests(Base):
    def save(self, client, product):
        return client.post(WISHLIST, {"product_id": product.id}, format="json")

    def test_add_is_idempotent_and_lists_ids(self):
        p = self.product()
        self.assertEqual(self.save(self.a, p).status_code, 201)
        r = self.save(self.a, p)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["ids"], [p.id])
        self.assertEqual(WishlistItem.objects.count(), 1)
        self.assertEqual(self.a.get(WISHLIST + "ids/").data["ids"], [p.id])

    def test_list_returns_product_cards_newest_first_with_store(self):
        p1, p2 = self.product("First"), self.product("Second")
        self.save(self.a, p1)
        self.save(self.a, p2)
        rows = self.a.get(WISHLIST).data["results"]
        self.assertEqual([r["name"] for r in rows], ["Second", "First"])
        self.assertEqual(rows[0]["store"]["slug"], "odisha-crafts")

    def test_remove_and_removing_twice_is_fine(self):
        p = self.product()
        self.save(self.a, p)
        r = self.a.delete(f"{WISHLIST}{p.id}/")
        self.assertEqual(r.data["ids"], [])
        self.assertEqual(self.a.delete(f"{WISHLIST}{p.id}/").status_code, 200)

    def test_wishlists_are_private_per_customer(self):
        p = self.product()
        self.save(self.a, p)
        self.assertEqual(self.b.get(WISHLIST).data["results"], [])
        self.assertEqual(self.b.get(WISHLIST + "ids/").data["ids"], [])
        self.b.delete(f"{WISHLIST}{p.id}/")  # bob cannot remove alice's entry
        self.assertEqual(WishlistItem.objects.filter(user=self.alice).count(), 1)

    def test_unavailable_products_cannot_be_saved_and_disappear_when_hidden(self):
        pending = Product.objects.create(seller=self.seller, category=self.cat, name="Pending", description="d",
                                         price=1, mrp=2, stock=1, status="pending")
        self.assertEqual(self.save(self.a, pending).status_code, 400)
        p = self.product()
        self.save(self.a, p)
        Product.objects.filter(pk=p.pk).update(is_active=False)
        self.assertEqual(self.a.get(WISHLIST).data["results"], [])
        self.assertEqual(self.a.get(WISHLIST + "ids/").data["ids"], [])

    def test_bad_input_and_limit(self):
        self.assertEqual(self.a.post(WISHLIST, {}, format="json").status_code, 400)
        self.assertEqual(self.a.post(WISHLIST, {"product_id": "abc"}, format="json").status_code, 400)
        self.assertEqual(self.a.post(WISHLIST, {"product_id": 99999}, format="json").status_code, 400)
        with self.settings(MAX_WISHLIST_ITEMS=1):
            self.assertEqual(self.save(self.a, self.product("A")).status_code, 201)
            self.assertEqual(self.save(self.a, self.product("B")).status_code, 400)
