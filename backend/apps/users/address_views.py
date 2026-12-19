"""Customer delivery addresses. A customer only ever sees and changes their own."""
from django.conf import settings
from django.db import transaction
from rest_framework import generics, status
from rest_framework.response import Response

from .exceptions import BadRequest
from .models import Address, User
from .permissions import IsCustomer
from .serializers import AddressSerializer


class AddressListCreateView(generics.ListCreateAPIView):
    """GET /api/addresses/   POST /api/addresses/ (the first address becomes the default)"""

    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        user = self.request.user
        with transaction.atomic():
            User.objects.select_for_update().get(pk=user.pk)  # one create at a time per customer
            existing = Address.objects.filter(user=user)
            if existing.count() >= settings.MAX_ADDRESSES:
                raise BadRequest(f"You can save at most {settings.MAX_ADDRESSES} addresses.")
            make_default = bool(serializer.validated_data.get("is_default")) or not existing.exists()
            if make_default:
                existing.update(is_default=False)
            serializer.save(user=user, is_default=make_default)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    """PATCH to edit (send {"is_default": true} to make it the default). DELETE to remove."""

    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_update(self, serializer):
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                Address.objects.filter(user=self.request.user).exclude(pk=serializer.instance.pk).update(is_default=False)
            serializer.save()

    def destroy(self, request, *args, **kwargs):
        address = self.get_object()
        with transaction.atomic():
            was_default = address.is_default
            address.delete()
            if was_default:  # hand the default to the most recently used address
                nxt = Address.objects.filter(user=request.user).first()
                if nxt:
                    nxt.is_default = True
                    nxt.save(update_fields=["is_default"])
        return Response(status=status.HTTP_204_NO_CONTENT)
