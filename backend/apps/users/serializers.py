from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import SELF_REGISTER_ROLES, Role, User, phone_validator


class UserSerializer(serializers.ModelSerializer):
    """Logged in user ra details. role ebam is_approved kebal read-only."""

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
            raise serializers.ValidationError("Ehi email re account aga ru achhi.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Password match karuni."})
        temp_user = User(email=attrs["email"], full_name=attrs["full_name"])
        password_validation.validate_password(attrs["password"], temp_user)
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        password = validated_data.pop("password")
        # is_approved manager nije thik kare: customer=True, seller/delivery=False
        return User.objects.create_user(password=password, **validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Purani password thik nuhe.")
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class LoginSerializer(TokenObtainPairSerializer):
    """Email case-insensitive. Token re role thae, response re user details asiba."""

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
