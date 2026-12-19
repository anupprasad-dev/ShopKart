import io
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from apps.products.models import Category, Product, ProductImage
from apps.users.models import User

from .commission import split_amount
from .fields import _fernet
from .models import SellerProfile
from .testing import make_store

PASSWORD = "Sh0pKart#2026"
STORE = "/api/seller/store/"

PAYLOAD = {
    "store_name": "Odisha Crafts",
    "description": "Handmade goods",
    "support_phone": "9876543210",
    "address_line1": "12 MG Road",
    "city": "Bhubaneswar",
    "state": "Odisha",
    "pincode": "751001",
}
BANK = {
    "pan_number": "abcde1234f",
    "gst_number": "21ABCDE1234F1Z5",
    "bank_account_holder": "Ravi Kumar",
    "bank_name": "State Bank of India",
    "bank_account_number": "123456789012",
    "bank_ifsc": "sbin0001234",
}


def mk(email, role="seller", approved=True):
    return User.objects.create_user(
        email, PASSWORD, full_name=email.split("@")[0], role=role, is_approved=approved, phone="9876543210"
    )


def login(user):
    c = APIClient()
    r = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return c


def png(name="logo.png", fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "blue").save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


class Base(APITestCase):
    def setUp(self):
        cache.clear()
        self.seller = mk("seller@x.com")
        self.customer = mk("cust@x.com", "customer")
        self.pending = mk("pending@x.com", approved=False)
        self.staff = mk("staff@x.com", "staff")
        self.admin = User.objects.create_superuser("admin@x.com", PASSWORD, full_name="Admin")
        self.s = login(self.seller)


class StoreSetupTests(Base):
    def test_no_store_yet_is_404_then_put_creates_it(self):
        self.assertEqual(self.s.get(STORE).status_code, 404)
        r = self.s.put(STORE, PAYLOAD, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["slug"], "odisha-crafts")
        self.assertTrue(r.data["is_complete"])
        self.assertFalse(r.data["payout_ready"])
        self.assertEqual(SellerProfile.objects.get().user, self.seller)
        self.assertEqual(self.s.get(STORE).status_code, 200)
        # saving again updates the same store
        r = self.s.put(STORE, {**PAYLOAD, "description": "New text"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SellerProfile.objects.count(), 1)

    def test_commission_slug_and_user_cannot_be_set_by_the_seller(self):
        r = self.s.put(STORE, {**PAYLOAD, "commission_percent": "0", "slug": "my-own-slug",
                               "user": self.admin.id}, format="json")
        self.assertEqual(r.status_code, 201)
        profile = SellerProfile.objects.get()
        self.assertEqual(profile.commission_percent, Decimal("10.00"))
        self.assertEqual(profile.slug, "odisha-crafts")
        self.assertEqual(profile.user, self.seller)

    def test_slug_does_not_change_when_store_is_renamed(self):
        self.s.put(STORE, PAYLOAD, format="json")
        r = self.s.patch(STORE, {"store_name": "Totally New Name"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["slug"], "odisha-crafts")

    def test_patch_before_store_exists_is_404(self):
        self.assertEqual(self.s.patch(STORE, {"city": "Cuttack"}, format="json").status_code, 404)

    def test_only_approved_sellers_can_use_it(self):
        self.assertEqual(login(self.pending).get(STORE).status_code, 403)
        self.assertEqual(login(self.customer).put(STORE, PAYLOAD, format="json").status_code, 403)
        self.assertEqual(login(self.staff).get(STORE).status_code, 403)
        self.assertEqual(self.client.get(STORE).status_code, 401)

    def test_each_seller_only_sees_their_own_store(self):
        make_store(self.seller, store_name="Mine")
        other = mk("other@x.com")
        make_store(other, store_name="Theirs")
        self.assertEqual(self.s.get(STORE).data["store_name"], "Mine")
        self.assertEqual(login(other).get(STORE).data["store_name"], "Theirs")


class ValidationTests(Base):
    def put(self, **over):
        return self.s.put(STORE, {**PAYLOAD, **over}, format="json")

    def test_field_rules(self):
        bad = [
            {"pincode": "12345"}, {"pincode": "012345"}, {"state": "Narnia"},
            {"support_phone": "12345"}, {"store_name": "ab"}, {"store_name": "<script>alert(1)</script>"},
            {"address_line1": ""}, {"city": ""},
        ]
        for over in bad:
            self.assertEqual(self.put(**over).status_code, 400, over)

    def test_store_name_unique_ignoring_case_and_extra_spaces(self):
        make_store(mk("other@x.com"), store_name="Odisha Crafts")
        self.assertEqual(self.put(store_name="odisha  CRAFTS").status_code, 400)

    def test_can_keep_own_store_name(self):
        self.put()
        self.assertEqual(self.put().status_code, 200)

    def test_pan_gst_ifsc_and_account_formats(self):
        self.put()
        for over in ({"pan_number": "12345"}, {"gst_number": "NOTAGST"}, {"bank_ifsc": "BAD"},
                     {"bank_account_number": "12ab"}, {"bank_account_number": "123"}):
            r = self.s.patch(STORE, {**BANK, **over, "password": PASSWORD}, format="json")
            self.assertEqual(r.status_code, 400, over)

    def test_bank_details_are_all_or_nothing(self):
        self.put()
        r = self.s.patch(STORE, {"bank_account_number": "123456789012", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("bank_ifsc", r.data)
        self.assertIn("bank_account_holder", r.data)


class SecretsTests(Base):
    def setUp(self):
        super().setUp()
        self.s.put(STORE, PAYLOAD, format="json")

    def save_bank(self, password=PASSWORD, **over):
        body = {**BANK, **over}
        if password is not None:
            body["password"] = password
        return self.s.patch(STORE, body, format="json")

    def test_api_returns_masked_values_and_never_the_secrets(self):
        r = self.save_bank()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["bank_account_masked"], "XXXXXXXX9012")
        self.assertEqual(r.data["pan_masked"], "XXXXXX234F")
        self.assertTrue(r.data["payout_ready"])
        self.assertEqual(r.data["bank_ifsc"], "SBIN0001234")  # normalised to upper case
        data = dict(self.s.get(STORE).data)
        data.pop("gst_number")  # a GSTIN contains the PAN by design, and it is not a secret
        body = str(data)
        self.assertNotIn("123456789012", body)
        self.assertNotIn("ABCDE1234F", body)
        self.assertNotIn(PASSWORD, body)
        for key in ("bank_account_number", "pan_number", "password"):
            self.assertNotIn(key, self.s.get(STORE).data)

    def test_secrets_are_encrypted_in_the_database(self):
        self.save_bank()
        with connection.cursor() as cursor:
            cursor.execute("SELECT bank_account_number, pan_number FROM sellers_sellerprofile")
            raw_account, raw_pan = cursor.fetchone()
        self.assertNotIn("123456789012", raw_account)
        self.assertNotIn("ABCDE1234F", raw_pan)
        self.assertEqual(_fernet().decrypt(raw_account.encode()).decode(), "123456789012")
        # and the model reads them back normally
        self.assertEqual(SellerProfile.objects.get().bank_account_number, "123456789012")

    def test_password_is_required_to_set_or_change_bank_details(self):
        self.assertEqual(self.save_bank(password=None).status_code, 400)
        self.assertEqual(self.save_bank(password="wrong").status_code, 400)
        self.assertEqual(SellerProfile.objects.get().bank_account_number, "")
        self.assertEqual(self.save_bank().status_code, 200)
        # changing the account number later needs the password again
        r = self.s.patch(STORE, {"bank_account_number": "999999999999"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.s.patch(STORE, {"bank_account_number": "999999999999", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["bank_account_masked"], "XXXXXXXX9999")

    def test_normal_edits_and_unchanged_secrets_need_no_password(self):
        self.save_bank()
        r = self.s.patch(STORE, {"description": "Better text", "city": "Puri"}, format="json")
        self.assertEqual(r.status_code, 200)
        # the form sends the unchanged non-secret bank fields again, and a blank secret means "keep"
        r = self.s.put(STORE, {**PAYLOAD, "bank_account_holder": "Ravi Kumar", "bank_ifsc": "SBIN0001234",
                               "bank_name": "State Bank of India", "bank_account_number": "", "pan_number": ""},
                       format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(SellerProfile.objects.get().bank_account_number, "123456789012")

    def test_password_guessing_is_rate_limited(self):
        codes = [self.save_bank(password=f"guess{i}").status_code for i in range(12)]
        self.assertIn(429, codes)
        self.assertEqual(SellerProfile.objects.get().bank_account_number, "")


class LogoTests(Base):
    def test_upload_replace_and_remove_logo(self):
        r = self.s.put(STORE, {**PAYLOAD, "logo": png()}, format="multipart")
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["logo_url"])
        first = SellerProfile.objects.get().logo.name
        r = self.s.patch(STORE, {"logo": png("two.png")}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(SellerProfile.objects.get().logo.name, first)
        r = self.s.patch(STORE, {"remove_logo": "true"}, format="multipart")
        self.assertEqual(r.data["logo_url"], None)
        self.assertFalse(SellerProfile.objects.get().logo)

    def test_non_image_and_disallowed_format_rejected(self):
        fake = SimpleUploadedFile("evil.png", b"<script>x</script>", content_type="image/png")
        self.assertEqual(self.s.put(STORE, {**PAYLOAD, "logo": fake}, format="multipart").status_code, 400)
        self.assertEqual(self.s.put(STORE, {**PAYLOAD, "logo": png("a.gif", "GIF")}, format="multipart").status_code, 400)
        self.assertEqual(SellerProfile.objects.count(), 0)


class ProductGateTests(Base):
    def product(self):
        cat = Category.objects.create(name="Misc")
        return {"name": "Thing", "description": "A thing here", "category": cat.id,
                "price": "10", "mrp": "20", "stock": 1}

    def test_cannot_add_product_without_a_store(self):
        r = self.s.post("/api/seller/products/", self.product(), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["detail"], "Complete your store profile before adding products.")
        self.assertEqual(Product.objects.count(), 0)

    def test_can_add_product_after_store_is_set_up(self):
        self.s.put(STORE, PAYLOAD, format="json")
        self.assertEqual(self.s.post("/api/seller/products/", self.product(), format="json").status_code, 201)


class PublicStoreTests(Base):
    def setUp(self):
        super().setUp()
        self.store = make_store(self.seller, store_name="Odisha Crafts")
        cat = Category.objects.create(name="Misc")
        self.product = Product.objects.create(seller=self.seller, category=cat, name="Pot", description="d",
                                              price=10, mrp=20, status="approved")
        ProductImage.objects.create(product=self.product, image=png(), is_primary=True)

    def test_public_store_page_shows_safe_details_only(self):
        r = self.client.get("/api/stores/odisha-crafts/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["store_name"], "Odisha Crafts")
        self.assertEqual(r.data["product_count"], 1)
        text = str(r.data)
        for private in ("9876543210", "12 MG Road", "751001", "seller@x.com", "commission"):
            self.assertNotIn(private, text)

    def test_store_hidden_when_seller_is_blocked_or_unapproved(self):
        User.objects.filter(pk=self.seller.pk).update(is_active=False)
        self.assertEqual(self.client.get("/api/stores/odisha-crafts/").status_code, 404)
        User.objects.filter(pk=self.seller.pk).update(is_active=True, is_approved=False)
        self.assertEqual(self.client.get("/api/stores/odisha-crafts/").status_code, 404)

    def test_unknown_store_is_404(self):
        self.assertEqual(self.client.get("/api/stores/nope/").status_code, 404)

    def test_products_show_the_store_and_can_be_filtered_by_it(self):
        other = mk("other@x.com")
        make_store(other, store_name="Other Shop")
        cat = Category.objects.get(name="Misc")
        Product.objects.create(seller=other, category=cat, name="Lamp", description="d", price=5, mrp=9,
                               status="approved")
        listing = self.client.get("/api/products/?store=odisha-crafts").data["results"]
        self.assertEqual([p["name"] for p in listing], ["Pot"])
        self.assertEqual(listing[0]["store"], {"name": "Odisha Crafts", "slug": "odisha-crafts"})
        detail = self.client.get(f"/api/products/{self.product.slug}/").data
        self.assertEqual(detail["store"]["slug"], "odisha-crafts")
        self.assertNotIn("seller", detail)

    def test_product_without_a_store_still_works(self):
        SellerProfile.objects.all().delete()
        r = self.client.get(f"/api/products/{self.product.slug}/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.data["store"])


class AdminStoreTests(Base):
    def setUp(self):
        super().setUp()
        self.store = make_store(self.seller, store_name="Odisha Crafts", pan_number="ABCDE1234F",
                                bank_account_holder="Ravi", bank_account_number="123456789012",
                                bank_ifsc="SBIN0001234")
        self.url = f"/api/admin/users/{self.seller.id}/store/"

    def test_staff_and_admin_can_view_but_secrets_stay_masked(self):
        for user in (self.staff, self.admin):
            r = login(user).get(self.url)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data["seller_email"], "seller@x.com")
            self.assertEqual(r.data["bank_account_masked"], "XXXXXXXX9012")
            self.assertNotIn("123456789012", str(r.data))
            self.assertNotIn("ABCDE1234F", str(r.data))
            self.assertEqual(r.data["commission_percent"], "10.00")

    def test_only_admin_can_change_commission(self):
        self.assertEqual(login(self.staff).patch(self.url, {"commission_percent": "5"}, format="json").status_code, 403)
        r = login(self.admin).patch(self.url, {"commission_percent": "12.5"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["commission_percent"], "12.50")
        self.store.refresh_from_db()
        self.assertEqual(self.store.commission_percent, Decimal("12.50"))

    def test_commission_limits(self):
        admin = login(self.admin)
        for bad in ("-1", "50.01", "abc", ""):
            self.assertEqual(admin.patch(self.url, {"commission_percent": bad}, format="json").status_code, 400, bad)
        self.assertEqual(admin.patch(self.url, {"commission_percent": "0"}, format="json").status_code, 200)

    def test_other_roles_blocked_and_non_sellers_404(self):
        self.assertEqual(login(self.seller).get(self.url).status_code, 403)
        self.assertEqual(login(self.customer).get(self.url).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(login(self.admin).get(f"/api/admin/users/{self.customer.id}/store/").status_code, 404)
        no_store = mk("nostore@x.com")
        self.assertEqual(login(self.admin).get(f"/api/admin/users/{no_store.id}/store/").status_code, 404)


class CommissionTests(APITestCase):
    def test_split_adds_up_exactly(self):
        self.assertEqual(split_amount(Decimal("999.00"), Decimal("10")), (Decimal("99.90"), Decimal("899.10")))
        commission, seller = split_amount(Decimal("33.33"), Decimal("10"))
        self.assertEqual(commission, Decimal("3.33"))
        self.assertEqual(commission + seller, Decimal("33.33"))

    def test_rounding_is_half_up_and_edges(self):
        self.assertEqual(split_amount(Decimal("0.05"), Decimal("10"))[0], Decimal("0.01"))
        self.assertEqual(split_amount(Decimal("100"), Decimal("0")), (Decimal("0.00"), Decimal("100")))
        self.assertEqual(split_amount(Decimal("100"), Decimal("100")), (Decimal("100.00"), Decimal("0.00")))

    def test_bad_input_rejected(self):
        for args in ((Decimal("-1"), Decimal("10")), (Decimal("10"), Decimal("101")), (Decimal("10"), Decimal("-1"))):
            with self.assertRaises(ValueError):
                split_amount(*args)

    def test_new_seller_gets_the_default_rate_from_settings(self):
        store = make_store(mk("a@x.com"))
        self.assertEqual(store.commission_percent, Decimal("10.00"))
        with self.settings(COMMISSION_PERCENT=12):
            self.assertEqual(make_store(mk("b@x.com")).commission_percent, Decimal("12.00"))
