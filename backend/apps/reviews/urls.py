from django.urls import path

from . import views

urlpatterns = [
    path("products/<slug:slug>/reviews/", views.ProductReviewsView.as_view(), name="product-reviews"),
    path("products/<slug:slug>/reviews/mine/", views.MyProductReviewView.as_view(), name="my-product-review"),
    path("reviews/<int:pk>/", views.ReviewDetailView.as_view(), name="review"),
    path("seller/reviews/", views.SellerReviewListView.as_view(), name="seller-reviews"),
    path("seller/reviews/<int:pk>/reply/", views.SellerReplyView.as_view(), name="seller-review-reply"),
    path("admin/reviews/", views.AdminReviewListView.as_view(), name="admin-reviews"),
    path("admin/reviews/<int:pk>/hide/", views.AdminReviewActionView.as_view(action="hide"), name="admin-review-hide"),
    path("admin/reviews/<int:pk>/unhide/", views.AdminReviewActionView.as_view(action="unhide"), name="admin-review-unhide"),
    path("admin/reviews/<int:pk>/reply/", views.AdminReplyDeleteView.as_view(), name="admin-review-reply"),
]
