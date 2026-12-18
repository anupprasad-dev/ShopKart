from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = ("email", "full_name", "role", "is_approved", "is_active", "date_joined")
    list_filter = ("role", "is_approved", "is_active")
    search_fields = ("email", "full_name", "phone")
    actions = ["approve_users", "block_users"]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "phone")}),
        ("Role", {"fields": ("role", "is_approved")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "phone", "role", "is_approved", "password1", "password2"),
            },
        ),
    )

    @admin.action(description="Selected user ku approve kara")
    def approve_users(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description="Selected user ku block kara")
    def block_users(self, request, queryset):
        queryset.exclude(pk=request.user.pk).update(is_active=False)
