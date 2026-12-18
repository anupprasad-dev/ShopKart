"""
Role based permissions. Pratyek API re ehi class use kariba.

Udaharan:
    class SellerProductView(...):
        permission_classes = [IsSeller]
"""
from rest_framework.permissions import BasePermission

from .models import Role


class RolePermission(BasePermission):
    roles: tuple = ()
    require_approved = False

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role not in self.roles:
            return False
        if self.require_approved and not user.is_approved:
            return False
        return True


class IsCustomer(RolePermission):
    roles = (Role.CUSTOMER,)


class IsSeller(RolePermission):
    roles = (Role.SELLER,)
    require_approved = True


class IsDeliveryPartner(RolePermission):
    roles = (Role.DELIVERY,)
    require_approved = True


class IsStaffRole(RolePermission):
    """Staff ebam Admin duiku dei."""
    roles = (Role.STAFF, Role.ADMIN)


class IsAdminRole(RolePermission):
    roles = (Role.ADMIN,)
