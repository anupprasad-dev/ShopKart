from django.urls import path

from . import views

urlpatterns = [
    path("seller/store/", views.SellerStoreView.as_view(), name="seller-store"),
    path("stores/<slug:slug>/", views.PublicStoreView.as_view(), name="public-store"),
    path("admin/users/<int:pk>/store/", views.AdminSellerStoreView.as_view(), name="admin-seller-store"),
]
