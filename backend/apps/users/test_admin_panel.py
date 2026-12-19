from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from apps.products.models import Category, Product
from apps.sellers.testing import make_store

from .models import Role, User

PASSWORD = "Sh0pKart#2026"
USERS = "/api/admin/users/"


def mk(email, role, approved=True):
    user = User.objects.create_user(
        email, PASSWORD, full_name=email.split("@")[0], role=role, is_approved=approved, phone="9876543210"
    )
    if role == "seller":
        make_store(user)
    return user


def login_client(user):
    client = APIClient()
    r = client.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    return client


class PanelBase(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser("admin@x.com", PASSWORD, full_name="Admin")
        self.admin2 = User.objects.create_superuser("admin2@x.com", PASSWORD, full_name="Admin Two")
        self.staff = mk("staff@x.com", "staff")
        self.staff2 = mk("staff2@x.com", "staff")
        self.seller = mk("seller@x.com", "seller", approved=False)
        self.delivery = mk("delivery@x.com", "delivery", approved=False)
        self.customer = mk("cust@x.com", "customer")
        self.a = login_client(self.admin)
        self.s = login_client(self.staff)

    def ids(self, response):
        return {u["email"] for u in response.data["results"]}


class UserListTests(PanelBase):
    def test_staff_cannot_see_staff_or_admin_accounts(self):
        r = self.s.get(USERS)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.ids(r), {"seller@x.com", "delivery@x.com", "cust@x.com"})

    def test_admin_sees_everyone(self):
        self.assertEqual(len(self.a.get(USERS).data["results"]), 7)

    def test_filters_and_search(self):
        r = self.s.get(f"{USERS}?role=seller&is_approved=false")
        self.assertEqual(self.ids(r), {"seller@x.com"})
        self.assertEqual(self.ids(self.s.get(f"{USERS}?is_approved=false")), {"seller@x.com", "delivery@x.com"})
        self.assertEqual(self.ids(self.s.get(f"{USERS}?search=cust")), {"cust@x.com"})

    def test_passwords_are_never_exposed(self):
        row = self.a.get(USERS).data["results"][0]
        self.assertNotIn("password", row)

    def test_customers_sellers_and_anonymous_are_blocked(self):
        for user in (self.customer, self.seller, self.delivery):
            c = login_client(user)
            self.assertEqual(c.get(USERS).status_code, 403)
            self.assertEqual(c.get("/api/admin/stats/").status_code, 403)
        self.assertEqual(self.client.get(USERS).status_code, 401)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 401)


class ApprovalTests(PanelBase):
    def seller_can_create_product(self, client):
        cat = Category.objects.get_or_create(name="Misc")[0]
        r = client.post("/api/seller/products/", {"name": "Thing", "description": "A thing here",
                        "category": cat.id, "price": "10", "mrp": "20", "stock": 1}, format="json")
        return r.status_code == 201

    def test_staff_approves_seller_who_can_then_work(self):
        seller_client = login_client(self.seller)
        self.assertFalse(self.seller_can_create_product(seller_client))
        r = self.s.patch(f"{USERS}{self.seller.id}/", {"is_approved": True}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["is_approved"])
        # the same already-issued token works right away
        self.assertTrue(self.seller_can_create_product(seller_client))

    def test_revoking_approval_takes_effect_immediately(self):
        self.s.patch(f"{USERS}{self.seller.id}/", {"is_approved": True}, format="json")
        seller_client = login_client(self.seller)
        self.assertTrue(self.seller_can_create_product(seller_client))
        self.s.patch(f"{USERS}{self.seller.id}/", {"is_approved": False}, format="json")
        self.assertFalse(self.seller_can_create_product(seller_client))

    def test_approval_only_applies_to_sellers_and_delivery(self):
        r = self.s.patch(f"{USERS}{self.customer.id}/", {"is_approved": True}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.s.patch(f"{USERS}{self.delivery.id}/", {"is_approved": True}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_only_approval_and_active_can_be_changed(self):
        r = self.s.patch(f"{USERS}{self.seller.id}/",
                         {"role": "admin", "email": "hacked@x.com", "is_superuser": True}, format="json")
        self.assertEqual(r.status_code, 200)
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.role, Role.SELLER)
        self.assertEqual(self.seller.email, "seller@x.com")
        self.assertFalse(self.seller.is_superuser)


class BlockTests(PanelBase):
    def test_blocking_ends_all_sessions_and_stops_login(self):
        victim = APIClient()
        victim.post("/api/auth/login/", {"email": "cust@x.com", "password": PASSWORD}, format="json")
        access = victim.post("/api/auth/refresh/").data["access"]  # a live session
        victim.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(victim.get("/api/auth/me/").status_code, 200)

        r = self.s.patch(f"{USERS}{self.customer.id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 200)

        self.assertEqual(victim.get("/api/auth/me/").status_code, 401)       # access token stops working
        victim.credentials()
        self.assertEqual(victim.post("/api/auth/refresh/").status_code, 401)  # refresh token is dead
        fresh = APIClient()
        self.assertEqual(fresh.post("/api/auth/login/", {"email": "cust@x.com", "password": PASSWORD},
                                    format="json").status_code, 401)

    def test_unblock_allows_login_again(self):
        self.s.patch(f"{USERS}{self.customer.id}/", {"is_active": False}, format="json")
        self.s.patch(f"{USERS}{self.customer.id}/", {"is_active": True}, format="json")
        r = APIClient().post("/api/auth/login/", {"email": "cust@x.com", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_nobody_can_modify_themselves_or_an_admin(self):
        self.assertEqual(self.a.patch(f"{USERS}{self.admin.id}/", {"is_active": False}, format="json").status_code, 404)
        self.assertEqual(self.a.patch(f"{USERS}{self.admin2.id}/", {"is_active": False}, format="json").status_code, 404)
        self.assertEqual(self.s.patch(f"{USERS}{self.admin.id}/", {"is_active": False}, format="json").status_code, 404)
        self.assertEqual(self.s.patch(f"{USERS}{self.staff.id}/", {"is_active": False}, format="json").status_code, 404)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_staff_cannot_touch_staff_but_admin_can(self):
        self.assertEqual(self.s.patch(f"{USERS}{self.staff2.id}/", {"is_active": False}, format="json").status_code, 404)
        self.assertEqual(self.a.patch(f"{USERS}{self.staff2.id}/", {"is_active": False}, format="json").status_code, 200)

    def test_customer_cannot_use_patch_endpoint(self):
        c = login_client(self.customer)
        self.assertEqual(c.patch(f"{USERS}{self.seller.id}/", {"is_approved": True}, format="json").status_code, 403)


class CreateStaffTests(PanelBase):
    payload = {"email": "New.Staff@x.com", "full_name": "New Staff", "phone": "9123456780", "password": PASSWORD}

    def test_only_admin_can_create_staff(self):
        self.assertEqual(self.s.post(USERS, self.payload, format="json").status_code, 403)
        self.assertEqual(login_client(self.customer).post(USERS, self.payload, format="json").status_code, 403)
        r = self.a.post(USERS, self.payload, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["role"], "staff")
        self.assertNotIn("password", r.data)
        user = User.objects.get(email="new.staff@x.com")
        self.assertTrue(user.is_approved)
        self.assertFalse(user.is_staff or user.is_superuser)

    def test_role_in_payload_is_ignored(self):
        r = self.a.post(USERS, {**self.payload, "role": "admin", "is_superuser": True}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(User.objects.get(email="new.staff@x.com").role, Role.STAFF)

    def test_duplicate_email_and_weak_password_rejected(self):
        self.assertEqual(self.a.post(USERS, {**self.payload, "email": "cust@x.com"}, format="json").status_code, 400)
        self.assertEqual(self.a.post(USERS, {**self.payload, "password": "12345678"}, format="json").status_code, 400)

    def test_new_staff_can_log_in_and_use_the_panel(self):
        self.a.post(USERS, self.payload, format="json")
        c = APIClient()
        r = c.post("/api/auth/login/", {"email": "new.staff@x.com", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        self.assertEqual(c.get(USERS).status_code, 200)


class StatsTests(PanelBase):
    def test_dashboard_numbers(self):
        cat = Category.objects.create(name="Misc")
        for status in ("pending", "pending", "approved", "rejected"):
            Product.objects.create(seller=self.seller, category=cat, name=f"P {status}", description="d",
                                   price=1, mrp=2, status=status)
        data = self.s.get("/api/admin/stats/").data
        self.assertEqual(data["users"], {"customers": 1, "sellers": 1, "delivery": 1, "staff": 2})
        self.assertEqual(data["pending_approvals"], {"sellers": 1, "delivery": 1})
        self.assertEqual(data["products"], {"pending": 2, "approved": 1, "rejected": 1})


class AdminCategoryTests(PanelBase):
    CATS = "/api/admin/categories/"

    def test_staff_creates_renames_and_hides(self):
        r = self.s.post(self.CATS, {"name": "Toys"}, format="json")
        self.assertEqual(r.status_code, 201)
        cid = r.data["id"]
        r = self.s.patch(f"{self.CATS}{cid}/", {"name": "Kids Toys", "is_active": False}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["name"], "Kids Toys")
        self.assertFalse(r.data["is_active"])
        # hidden from the public list, still visible in the panel
        self.assertEqual(len(self.client.get("/api/categories/").data), 0)
        self.assertEqual(len(self.s.get(self.CATS).data), 1)

    def test_duplicate_name_under_same_parent_rejected(self):
        self.s.post(self.CATS, {"name": "Toys"}, format="json")
        self.assertEqual(self.s.post(self.CATS, {"name": "toys"}, format="json").status_code, 400)

    def test_depth_and_parent_rules(self):
        root = self.s.post(self.CATS, {"name": "Root"}, format="json").data
        child = self.s.post(self.CATS, {"name": "Child", "parent": root["id"]}, format="json")
        self.assertEqual(child.status_code, 201)
        # a third level is not allowed
        self.assertEqual(self.s.post(self.CATS, {"name": "Deep", "parent": child.data["id"]},
                                     format="json").status_code, 400)
        other = self.s.post(self.CATS, {"name": "Other"}, format="json").data
        # a category that has children cannot become a child itself
        self.assertEqual(self.s.patch(f"{self.CATS}{root['id']}/", {"parent": other["id"]},
                                      format="json").status_code, 400)
        # nor can a category be its own parent
        self.assertEqual(self.s.patch(f"{self.CATS}{other['id']}/", {"parent": other["id"]},
                                      format="json").status_code, 400)

    def test_list_shows_product_count(self):
        cat = Category.objects.create(name="Misc")
        for i in range(2):
            Product.objects.create(seller=self.seller, category=cat, name=f"P{i}", description="d", price=1, mrp=2)
        row = self.s.get(self.CATS).data[0]
        self.assertEqual(row["product_count"], 2)

    def test_delete_is_admin_only_and_blocked_when_in_use(self):
        used = Category.objects.create(name="Used")
        Product.objects.create(seller=self.seller, category=used, name="P", description="d", price=1, mrp=2)
        unused = Category.objects.create(name="Unused")
        self.assertEqual(self.s.delete(f"{self.CATS}{unused.id}/").status_code, 403)
        self.assertEqual(self.a.delete(f"{self.CATS}{used.id}/").status_code, 400)
        self.assertEqual(self.a.delete(f"{self.CATS}{unused.id}/").status_code, 204)
        self.assertFalse(Category.objects.filter(pk=unused.id).exists())

    def test_customers_and_sellers_cannot_manage_categories(self):
        for user in (self.customer, self.seller):
            self.assertEqual(login_client(user).post(self.CATS, {"name": "X"}, format="json").status_code, 403)
        self.assertEqual(self.client.post(self.CATS, {"name": "X"}, format="json").status_code, 401)


class DjangoAdminDisabledTests(APITestCase):
    def test_builtin_django_admin_is_not_exposed(self):
        self.assertEqual(self.client.get("/admin/").status_code, 404)
        self.assertEqual(self.client.get("/django-admin/").status_code, 404)
