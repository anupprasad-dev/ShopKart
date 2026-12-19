import io

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from apps.sellers.testing import make_store
from apps.users.models import User

from .models import Category, Product, ProductImage

PASSWORD = "Sh0pKart#2026"


def make_user(email, role, approved=True):
    return User.objects.create_user(
        email, PASSWORD, full_name=email.split("@")[0], role=role, is_approved=approved, phone="9876543210"
    )


def client_for(user):
    client = APIClient()
    r = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return client


def png_file(name="p.png", size=(20, 20), fmt="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, "red").save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


class BaseCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.seller = make_user("seller@x.com", "seller")
        self.other_seller = make_user("other@x.com", "seller")
        self.pending_seller = make_user("new@x.com", "seller", approved=False)
        for seller in (self.seller, self.other_seller, self.pending_seller):
            make_store(seller)
        self.customer = make_user("cust@x.com", "customer")
        self.staff = make_user("staff@x.com", "staff")
        self.electronics = Category.objects.create(name="Electronics")
        self.mobiles = Category.objects.create(name="Mobiles", parent=self.electronics)
        self.fashion = Category.objects.create(name="Fashion")
        self.s = client_for(self.seller)

    def product_payload(self, **over):
        data = {"name": "Phone X", "description": "A very good phone", "category": self.mobiles.id,
                "brand": "Acme", "price": "9000.00", "mrp": "10000.00", "stock": 5}
        data.update(over)
        return data

    def make_product(self, seller=None, status="approved", **over):
        fields = dict(seller=seller or self.seller, category=self.mobiles, name="Phone X",
                      description="desc", brand="Acme", price=9000, mrp=10000, stock=5, status=status)
        fields.update(over)
        p = Product.objects.create(**fields)
        ProductImage.objects.create(product=p, image=png_file(), is_primary=True)
        return p


class CategoryTests(BaseCase):
    def test_public_category_list(self):
        r = self.client.get("/api/categories/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 3)

    def test_slug_is_generated_and_unique(self):
        a = Category.objects.create(name="Toys")
        b = Category.objects.create(name="Toys", parent=self.fashion)
        self.assertEqual(a.slug, "toys")
        self.assertNotEqual(a.slug, b.slug)

    def test_only_staff_can_create_category(self):
        for user in (self.customer, self.seller):
            r = client_for(user).post("/api/admin/categories/", {"name": "Toys"}, format="json")
            self.assertEqual(r.status_code, 403)
        r = client_for(self.staff).post("/api/admin/categories/", {"name": "Toys"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["slug"], "toys")

    def test_third_level_category_rejected(self):
        r = client_for(self.staff).post(
            "/api/admin/categories/", {"name": "Deep", "parent": self.mobiles.id}, format="json")
        self.assertEqual(r.status_code, 400)


class SeedCommandTests(APITestCase):
    def test_seed_categories_is_repeatable(self):
        from django.core.management import call_command

        call_command("seed_categories", verbosity=0)
        first = Category.objects.count()
        call_command("seed_categories", verbosity=0)
        self.assertEqual(Category.objects.count(), first)
        self.assertTrue(Category.objects.filter(name="Mobiles", parent__name="Electronics").exists())


class SellerProductTests(BaseCase):
    def test_approved_seller_creates_pending_product(self):
        r = self.s.post("/api/seller/products/", self.product_payload(), format="json")
        self.assertEqual(r.status_code, 201)
        product = Product.objects.get(pk=r.data["id"])
        self.assertEqual(product.seller, self.seller)
        self.assertEqual(product.status, "pending")
        self.assertEqual(product.slug, "phone-x")

    def test_client_cannot_set_status_or_seller(self):
        r = self.s.post("/api/seller/products/",
                        self.product_payload(status="approved", seller=self.other_seller.id), format="json")
        self.assertEqual(r.status_code, 201)
        product = Product.objects.get(pk=r.data["id"])
        self.assertEqual(product.status, "pending")
        self.assertEqual(product.seller, self.seller)

    def test_unapproved_seller_customer_and_anonymous_blocked(self):
        self.assertEqual(client_for(self.pending_seller).post(
            "/api/seller/products/", self.product_payload(), format="json").status_code, 403)
        self.assertEqual(client_for(self.customer).get("/api/seller/products/").status_code, 403)
        self.assertEqual(self.client.get("/api/seller/products/").status_code, 401)

    def test_price_cannot_exceed_mrp_and_must_be_positive(self):
        r = self.s.post("/api/seller/products/", self.product_payload(price="20000"), format="json")
        self.assertEqual(r.status_code, 400)
        r = self.s.post("/api/seller/products/", self.product_payload(price="0"), format="json")
        self.assertEqual(r.status_code, 400)
        r = self.s.post("/api/seller/products/", self.product_payload(stock=-1), format="json")
        self.assertEqual(r.status_code, 400)

    def test_seller_only_sees_and_edits_own_products(self):
        mine = self.make_product()
        theirs = self.make_product(seller=self.other_seller, name="Other")
        r = self.s.get("/api/seller/products/")
        self.assertEqual([p["id"] for p in r.data["results"]], [mine.id])
        self.assertEqual(self.s.get(f"/api/seller/products/{theirs.id}/").status_code, 404)
        self.assertEqual(self.s.patch(f"/api/seller/products/{theirs.id}/", {"stock": 1}, format="json").status_code, 404)

    def test_price_edit_keeps_approval_but_name_edit_needs_review(self):
        p = self.make_product()
        self.s.patch(f"/api/seller/products/{p.id}/", {"price": "8000", "stock": 9}, format="json")
        p.refresh_from_db()
        self.assertEqual(p.status, "approved")
        self.assertEqual(p.stock, 9)
        self.s.patch(f"/api/seller/products/{p.id}/", {"name": "Phone X Pro"}, format="json")
        p.refresh_from_db()
        self.assertEqual(p.status, "pending")

    def test_seller_cannot_approve_own_product_via_patch(self):
        p = self.make_product(status="pending")
        self.s.patch(f"/api/seller/products/{p.id}/", {"status": "approved"}, format="json")
        p.refresh_from_db()
        self.assertEqual(p.status, "pending")


class PublicVisibilityTests(BaseCase):
    def test_only_approved_active_products_of_approved_sellers_are_public(self):
        visible = self.make_product(name="Visible")
        self.make_product(name="Pending", status="pending")
        self.make_product(name="Rejected", status="rejected")
        self.make_product(name="Hidden", is_active=False)
        self.make_product(name="Unapproved seller", seller=self.pending_seller)
        r = self.client.get("/api/products/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p["id"] for p in r.data["results"]], [visible.id])

    def test_detail_by_slug_and_hidden_product_404(self):
        p = self.make_product()
        hidden = self.make_product(name="Draft", status="pending")
        r = self.client.get(f"/api/products/{p.slug}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["images"]), 1)
        self.assertEqual(r.data["discount_percent"], 10)
        self.assertNotIn("seller", r.data)
        self.assertEqual(self.client.get(f"/api/products/{hidden.slug}/").status_code, 404)

    def test_expired_token_does_not_break_public_pages(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertEqual(self.client.get("/api/products/").status_code, 200)

    def test_search_price_brand_and_category_filters(self):
        self.make_product(name="Phone X", brand="Acme", price=9000, mrp=10000)
        self.make_product(name="Cotton Shirt", brand="Wear", price=500, mrp=800, category=self.fashion)
        ids = lambda q: sorted(p["name"] for p in self.client.get(f"/api/products/?{q}").data["results"])
        self.assertEqual(ids("search=shirt"), ["Cotton Shirt"])
        self.assertEqual(ids("min_price=1000"), ["Phone X"])
        self.assertEqual(ids("max_price=1000"), ["Cotton Shirt"])
        self.assertEqual(ids("brand=acme"), ["Phone X"])
        self.assertEqual(ids("category=fashion"), ["Cotton Shirt"])
        # parent category includes sub category products
        self.assertEqual(ids("category=electronics"), ["Phone X"])
        self.assertEqual(ids("category=mobiles"), ["Phone X"])

    def test_ordering_by_price(self):
        self.make_product(name="Cheap", price=100, mrp=200)
        self.make_product(name="Pricey", price=900, mrp=1000)
        names = [p["name"] for p in self.client.get("/api/products/?ordering=-price").data["results"]]
        self.assertEqual(names, ["Pricey", "Cheap"])


class StaffReviewTests(BaseCase):
    def test_staff_lists_and_approves_product(self):
        p = self.make_product(status="pending")
        staff = client_for(self.staff)
        r = staff.get("/api/admin/products/?status=pending")
        self.assertEqual([x["id"] for x in r.data["results"]], [p.id])
        self.assertEqual(r.data["results"][0]["seller_email"], "seller@x.com")
        self.assertEqual(staff.post(f"/api/admin/products/{p.id}/approve/").status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.status, "approved")
        self.assertEqual(p.reviewed_by, self.staff)
        self.assertIn(p.id, [x["id"] for x in self.client.get("/api/products/").data["results"]])

    def test_reject_needs_reason_and_seller_sees_it(self):
        p = self.make_product(status="pending")
        staff = client_for(self.staff)
        self.assertEqual(staff.post(f"/api/admin/products/{p.id}/reject/", {}, format="json").status_code, 400)
        r = staff.post(f"/api/admin/products/{p.id}/reject/", {"reason": "Blurry images"}, format="json")
        self.assertEqual(r.status_code, 200)
        seller_view = self.s.get(f"/api/seller/products/{p.id}/")
        self.assertEqual(seller_view.data["status"], "rejected")
        self.assertEqual(seller_view.data["rejection_reason"], "Blurry images")

    def test_cannot_approve_product_without_images(self):
        p = Product.objects.create(seller=self.seller, category=self.mobiles, name="No image",
                                   description="d", price=10, mrp=20)
        r = client_for(self.staff).post(f"/api/admin/products/{p.id}/approve/")
        self.assertEqual(r.status_code, 400)

    def test_sellers_and_customers_cannot_use_staff_endpoints(self):
        p = self.make_product(status="pending")
        for user in (self.seller, self.customer):
            c = client_for(user)
            self.assertEqual(c.get("/api/admin/products/").status_code, 403)
            self.assertEqual(c.post(f"/api/admin/products/{p.id}/approve/").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/products/").status_code, 401)


class ImageTests(BaseCase):
    def setUp(self):
        super().setUp()
        r = self.s.post("/api/seller/products/", self.product_payload(), format="json")
        self.pid = r.data["id"]
        self.url = f"/api/seller/products/{self.pid}/images/"

    def upload(self, f=None, client=None):
        return (client or self.s).post(self.url, {"image": f or png_file()}, format="multipart")

    def test_first_image_is_primary_next_are_not(self):
        a, b = self.upload(), self.upload()
        self.assertEqual(a.status_code, 201)
        self.assertTrue(a.data["is_primary"])
        self.assertFalse(b.data["is_primary"])

    def test_rejects_non_image_and_disallowed_format(self):
        fake = SimpleUploadedFile("evil.png", b"<script>alert(1)</script>", content_type="image/png")
        self.assertEqual(self.upload(fake).status_code, 400)
        self.assertEqual(self.upload(png_file("a.gif", fmt="GIF")).status_code, 400)
        self.assertEqual(ProductImage.objects.count(), 0)

    def test_rejects_too_large_image(self):
        with self.settings(MAX_IMAGE_SIZE_MB=0):
            self.assertEqual(self.upload().status_code, 400)

    def test_max_images_enforced(self):
        with self.settings(MAX_PRODUCT_IMAGES=2):
            self.assertEqual(self.upload().status_code, 201)
            self.assertEqual(self.upload().status_code, 201)
            self.assertEqual(self.upload().status_code, 400)

    def test_other_seller_cannot_upload_or_delete(self):
        img = self.upload().data
        other = client_for(self.other_seller)
        self.assertEqual(self.upload(client=other).status_code, 404)
        self.assertEqual(other.delete(f"{self.url}{img['id']}/").status_code, 404)
        self.assertEqual(ProductImage.objects.count(), 1)

    def test_set_primary_and_delete_promotes_next(self):
        a, b = self.upload().data, self.upload().data
        r = self.s.patch(f"{self.url}{b['id']}/", {"is_primary": True}, format="json")
        self.assertTrue(r.data["is_primary"])
        self.assertFalse(ProductImage.objects.get(pk=a["id"]).is_primary)
        self.assertEqual(self.s.delete(f"{self.url}{b['id']}/").status_code, 204)
        self.assertTrue(ProductImage.objects.get(pk=a["id"]).is_primary)

    def test_customer_cannot_upload(self):
        self.assertEqual(self.upload(client=client_for(self.customer)).status_code, 403)
