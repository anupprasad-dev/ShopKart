from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.sellers.constants import INDIAN_STATES
from apps.sellers.validators import PINCODE_RE, check

from .models import SELF_REGISTER_ROLES, Address, Role, User, phone_validator


class UserSerializer(serializers.ModelSerializer):
    """Details of the logged in user. role and is_approved are read-only."""

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "phone", "role", "is_approved", "date_joined")
        read_only_fields = ("id", "email", "role", "is_approved", "date_joined")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, style={"input_type": "password"})
    phone = serializers.CharField(validators=[phone_validator])
    role = serializers.ChoiceField(
        choices=[(r.value, r.label) for r in SELF_REGISTER_ROLES],
        default=Role.CUSTOMER,
    )

    class Meta:
        model = User
        fields = ("email", "full_name", "phone", "role", "password", "password2")

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        temp_user = User(email=attrs["email"], full_name=attrs["full_name"])
        password_validation.validate_password(attrs["password"], temp_user)
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        password = validated_data.pop("password")
        # is_approved is set by the manager: customer=True, seller/delivery=False
        return User.objects.create_user(password=password, **validated_data)


class AdminUserSerializer(serializers.ModelSerializer):
    """What the admin panel shows for each user (read-only)."""

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "phone", "role", "is_approved", "is_active",
                  "date_joined", "last_login")
        read_only_fields = fields


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    """The only things the panel may change on a user: approval and blocked/active."""

    class Meta:
        model = User
        fields = ("is_approved", "is_active")

    def validate_is_approved(self, value):
        if self.instance.role not in (Role.SELLER, Role.DELIVERY):
            raise serializers.ValidationError("Only sellers and delivery partners need approval.")
        return value


class StaffCreateSerializer(serializers.ModelSerializer):
    """Admin creates a Staff member. The role is fixed, the client cannot choose it."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    phone = serializers.CharField(validators=[phone_validator], required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ("email", "full_name", "phone", "password")

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate(self, attrs):
        temp_user = User(email=attrs["email"], full_name=attrs["full_name"])
        password_validation.validate_password(attrs["password"], temp_user)
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(
            password=password, role=Role.STAFF, is_approved=True, **validated_data
        )


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class LoginSerializer(TokenObtainPairSerializer):
    """Case-insensitive email. The token carries the role and the response includes user details."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token

    def validate(self, attrs):
        attrs[self.username_field] = attrs.get(self.username_field, "").strip().lower()
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ("id", "full_name", "phone", "line1", "line2", "landmark", "city", "state",
                  "pincode", "address_type", "is_default")
        read_only_fields = ("id",)

    def _tidy(self, value):
        return " ".join(value.split())

    validate_full_name = validate_line1 = validate_line2 = validate_landmark = validate_city = _tidy

    def validate_state(self, value):
        if value not in INDIAN_STATES:
            raise serializers.ValidationError("Select a valid state.")
        return value

    def validate_pincode(self, value):
        return check(value, PINCODE_RE, "Enter a valid 6-digit pincode.", upper=False)

    def validate_is_default(self, value):
        if value is False and self.instance is not None and self.instance.is_default:
            raise serializers.ValidationError("Make another address the default instead.")
        return value
