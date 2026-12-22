from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("api/", include("apps.users.urls")),
    path("api/", include("apps.products.urls")),
    path("api/", include("apps.sellers.urls")),
    path("api/", include("apps.orders.urls")),
    path("api/", include("apps.reviews.urls")),
]

# ShopKart has its own Admin Panel (React). Django's built-in admin is OFF by default.
# Turn it on only if you need it for debugging: ENABLE_DJANGO_ADMIN=True in .env
if settings.ENABLE_DJANGO_ADMIN:
    urlpatterns.append(path("django-admin/", admin.site.urls))
