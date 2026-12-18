from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    CUSTOMER = "customer", "Customer"
    SELLER = "seller", "Seller"
    DELIVERY = "delivery", "Delivery Partner"
    STAFF = "staff", "Staff"
    ADMIN = "admin", "Admin"


# Roles je nije register kari paribe. Staff ebam Admin kebal Admin baneibe.
SELF_REGISTER_ROLES = (Role.CUSTOMER, Role.SELLER, Role.DELIVERY)

phone_validator = RegexValidator(
    regex=r"^[6-9]\d{9}$",
    message="10 digit ra valid Indian mobile number dia.",
)


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email darkar.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)  # password hash hoi save hue
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        extra.setdefault("role", Role.CUSTOMER)
        # Customer auto approved. Seller ebam Delivery ku Staff/Admin approve karibe.
        extra.setdefault("is_approved", extra["role"] == Role.CUSTOMER)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra["is_staff"] = True
        extra["is_superuser"] = True
        extra["role"] = Role.ADMIN
        extra["is_approved"] = True
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=10, blank=True, validators=[phone_validator])
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER, db_index=True)
    is_approved = models.BooleanField(
        default=False,
        help_text="Seller ebam Delivery Partner ku approve na kale sehi kama kari paribe nahi.",
    )
    is_active = models.BooleanField(default=True)
    # is_staff = Django admin panel re dukiba adhikar. Website ra "staff role" alag.
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.email} ({self.role})"
