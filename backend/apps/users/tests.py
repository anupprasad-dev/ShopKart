from django.core.cache import cache
from rest_framework.test import APITestCase

from .models import Role, User

REGISTER = "/api/auth/register/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
LOGOUT = "/api/auth/logout/"
ME = "/api/auth/me/"
CHANGE_PW = "/api/auth/change-password/"

STRONG = "Sh0pKart#2026"


def payload(**over):
    data = {
        "email": "Ravi@Example.com",
        "full_name": "Ravi Kumar",
        "phone": "9876543210",
        "role": "customer",
        "password": STRONG,
        "password2": STRONG,
    }
    data.update(over)
    return data


class AuthTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters

    def login(self, email="ravi@example.com", password=STRONG):
        return self.client.post(LOGIN, {"email": email, "password": password}, format="json")

    # ---------------- register
    def test_customer_register_is_auto_approved(self):
        r = self.client.post(REGISTER, payload(), format="json")
        self.assertEqual(r.status_code, 201)
        user = User.objects.get(email="ravi@example.com")  # saved in lowercase
        self.assertTrue(user.is_approved)
        self.assertNotEqual(user.password, STRONG)  # stored hashed

    def test_seller_and_delivery_need_approval(self):
        for i, role in enumerate(["seller", "delivery"]):
            r = self.client.post(REGISTER, payload(email=f"u{i}@x.com", role=role), format="json")
            self.assertEqual(r.status_code, 201)
            self.assertFalse(User.objects.get(email=f"u{i}@x.com").is_approved)

    def test_cannot_self_register_as_admin_or_staff(self):
        for role in ["admin", "staff"]:
            r = self.client.post(REGISTER, payload(email=f"{role}@x.com", role=role), format="json")
            self.assertEqual(r.status_code, 400)
            self.assertFalse(User.objects.filter(email=f"{role}@x.com").exists())

    def test_cannot_register_as_superuser_via_extra_fields(self):
        r = self.client.post(REGISTER, payload(is_superuser=True, is_staff=True, is_approved=True,
                                                role="seller"), format="json")
        self.assertEqual(r.status_code, 201)
        user = User.objects.get(email="ravi@example.com")
        self.assertFalse(user.is_superuser or user.is_staff or user.is_approved)

    def test_weak_password_and_mismatch_rejected(self):
        r = self.client.post(REGISTER, payload(password="12345678", password2="12345678"), format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(REGISTER, payload(password2="Different#123"), format="json")
        self.assertEqual(r.status_code, 400)

    def test_duplicate_email_and_bad_phone_rejected(self):
        self.client.post(REGISTER, payload(), format="json")
        r = self.client.post(REGISTER, payload(email="RAVI@example.com"), format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(REGISTER, payload(email="b@x.com", phone="12345"), format="json")
        self.assertEqual(r.status_code, 400)

    # ---------------- login / refresh / logout
    def test_login_returns_access_and_sets_httponly_refresh_cookie(self):
        self.client.post(REGISTER, payload(), format="json")
        r = self.login(email="RAVI@example.com")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertNotIn("refresh", r.data)  # refresh token is not in the body
        self.assertEqual(r.data["user"]["role"], Role.CUSTOMER)
        cookie = r.cookies["shopkart_refresh"]
        self.assertTrue(cookie["httponly"])

    def test_wrong_password_401(self):
        self.client.post(REGISTER, payload(), format="json")
        self.assertEqual(self.login(password="wrong").status_code, 401)

    def test_blocked_user_cannot_login(self):
        self.client.post(REGISTER, payload(), format="json")
        User.objects.filter(email="ravi@example.com").update(is_active=False)
        self.assertEqual(self.login().status_code, 401)

    def test_refresh_rotates_and_old_token_dies(self):
        self.client.post(REGISTER, payload(), format="json")
        self.login()
        old_cookie = self.client.cookies["shopkart_refresh"].value
        r = self.client.post(REFRESH)
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        new_cookie = r.cookies["shopkart_refresh"].value
        self.assertNotEqual(old_cookie, new_cookie)
        # the old token must not work again
        self.client.cookies["shopkart_refresh"] = old_cookie
        self.assertEqual(self.client.post(REFRESH).status_code, 401)

    def test_refresh_without_cookie_401(self):
        self.assertEqual(self.client.post(REFRESH).status_code, 401)

    def test_logout_blacklists_refresh(self):
        self.client.post(REGISTER, payload(), format="json")
        self.login()
        token = self.client.cookies["shopkart_refresh"].value
        self.assertEqual(self.client.post(LOGOUT).status_code, 204)
        self.client.cookies["shopkart_refresh"] = token
        self.assertEqual(self.client.post(REFRESH).status_code, 401)

    def test_login_is_rate_limited(self):
        codes = [self.login(password="bad").status_code for _ in range(12)]
        self.assertIn(429, codes)

    # ---------------- me / password
    def test_me_requires_login(self):
        self.assertEqual(self.client.get(ME).status_code, 401)

    def test_me_update_cannot_change_role_or_approval(self):
        self.client.post(REGISTER, payload(role="seller"), format="json")
        access = self.login().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        r = self.client.patch(ME, {"full_name": "New Name", "role": "admin", "is_approved": True},
                              format="json")
        self.assertEqual(r.status_code, 200)
        user = User.objects.get(email="ravi@example.com")
        self.assertEqual(user.full_name, "New Name")
        self.assertEqual(user.role, Role.SELLER)
        self.assertFalse(user.is_approved)

    def test_change_password(self):
        self.client.post(REGISTER, payload(), format="json")
        access = self.login().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        bad = self.client.post(CHANGE_PW, {"old_password": "nope", "new_password": "N3w#Passw0rd!"},
                               format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post(CHANGE_PW, {"old_password": STRONG, "new_password": "N3w#Passw0rd!"},
                              format="json")
        self.assertEqual(ok.status_code, 200)
        self.client.credentials()
        self.assertEqual(self.login(password="N3w#Passw0rd!").status_code, 200)


class PermissionTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_role_permission_classes(self):
        from types import SimpleNamespace

        from .permissions import IsAdminRole, IsCustomer, IsSeller, IsStaffRole

        def req(role, approved=True):
            return SimpleNamespace(user=SimpleNamespace(is_authenticated=True, is_active=True,
                                                        role=role, is_approved=approved))

        self.assertTrue(IsCustomer().has_permission(req("customer"), None))
        self.assertFalse(IsCustomer().has_permission(req("seller"), None))
        self.assertTrue(IsSeller().has_permission(req("seller"), None))
        self.assertFalse(IsSeller().has_permission(req("seller", approved=False), None))
        self.assertTrue(IsStaffRole().has_permission(req("staff"), None))
        self.assertTrue(IsStaffRole().has_permission(req("admin"), None))
        self.assertFalse(IsAdminRole().has_permission(req("staff"), None))

    def test_create_superuser_gets_admin_role(self):
        u = User.objects.create_superuser("boss@x.com", "Adm1n#Pass99", full_name="Boss")
        self.assertEqual(u.role, Role.ADMIN)
        self.assertTrue(u.is_approved and u.is_staff and u.is_superuser)
