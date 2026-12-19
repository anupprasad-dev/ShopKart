from django.urls import path

from . import views, wishlist_views

urlpatterns = [
    # Wishlist (customers)
    path("wishlist/", wishlist_views.WishlistView.as_view(), name="wishlist"),
    path("wishlist/ids/", wishlist_views.WishlistIdsView.as_view(), name="wishlist-ids"),
    path("wishlist/<int:product_id>/", wishlist_views.WishlistRemoveView.as_view(), name="wishlist-remove"),
    # Public
    path("categories/", views.CategoryListView.as_view(), name="category-list"),
    path("products/", views.ProductListView.as_view(), name="product-list"),
    path("products/<slug:slug>/", views.ProductDetailView.as_view(), name="product-detail"),
    # Seller
    path("seller/products/", views.SellerProductListCreateView.as_view(), name="seller-products"),
    path("seller/products/<int:pk>/", views.SellerProductDetailView.as_view(), name="seller-product"),
    path("seller/products/<int:pk>/images/", views.SellerProductImageCreateView.as_view(),
         name="seller-product-images"),
    path("seller/products/<int:pk>/images/<int:image_id>/", views.SellerProductImageDetailView.as_view(),
         name="seller-product-image"),
    # Admin panel (Staff and Admin)
    path("admin/categories/", views.AdminCategoryListCreateView.as_view(), name="admin-categories"),
    path("admin/categories/<int:pk>/", views.AdminCategoryDetailView.as_view(), name="admin-category"),
    path("admin/products/", views.StaffProductListView.as_view(), name="admin-products"),
    path("admin/products/<int:pk>/approve/",
         views.StaffProductDecisionView.as_view(decision="approve"), name="admin-product-approve"),
    path("admin/products/<int:pk>/reject/",
         views.StaffProductDecisionView.as_view(decision="reject"), name="admin-product-reject"),
]
