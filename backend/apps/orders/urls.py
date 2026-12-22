from django.urls import path

from . import finance_views as fv
from . import views

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/items/", views.CartItemCreateView.as_view(), name="cart-item-add"),
    path("cart/items/<int:pk>/", views.CartItemDetailView.as_view(), name="cart-item"),
    # Customer orders
    path("orders/", views.OrderListCreateView.as_view(), name="orders"),
    path("orders/shipments/<str:number>/cancel/", views.CustomerCancelView.as_view(), name="order-cancel"),
    path("orders/<str:number>/", views.OrderDetailView.as_view(), name="order-detail"),
    # Seller
    path("seller/orders/", views.SellerOrderListView.as_view(), name="seller-orders"),
    path("seller/orders/<str:number>/", views.SellerOrderDetailView.as_view(), name="seller-order"),
    path("seller/orders/<str:number>/confirm/", views.SellerOrderActionView.as_view(action="confirm")),
    path("seller/orders/<str:number>/pack/", views.SellerOrderActionView.as_view(action="pack")),
    path("seller/orders/<str:number>/cancel/", views.SellerOrderActionView.as_view(action="cancel")),
    path("seller/earnings/", views.SellerEarningsView.as_view(), name="seller-earnings"),
    # Staff / Admin
    path("admin/orders/", views.AdminOrderListView.as_view(), name="admin-orders"),
    path("admin/orders/<str:number>/cancel/", views.AdminOrderCancelView.as_view(), name="admin-order-cancel"),
    path("admin/orders/<str:number>/reset-otp/", views.AdminOtpResetView.as_view(), name="admin-order-reset-otp"),
    # Money: reports, cash from partners, payouts to sellers
    path("admin/reports/", fv.AdminReportView.as_view(), name="admin-reports"),
    path("admin/reports/export/", fv.AdminReportExportView.as_view(), name="admin-reports-export"),
    path("admin/cash/", fv.AdminCashListView.as_view(), name="admin-cash"),
    path("admin/cash/<int:pk>/deposits/", fv.AdminCashDepositView.as_view(), name="admin-cash-deposits"),
    path("admin/payouts/", fv.AdminPayoutListView.as_view(), name="admin-payouts"),
    path("admin/payouts/<int:pk>/", fv.AdminPayoutDetailView.as_view(), name="admin-payout"),
    path("seller/payouts/", fv.SellerPayoutsView.as_view(), name="seller-payouts"),
    path("delivery/deposits/", fv.DeliveryDepositsView.as_view(), name="delivery-deposits"),
    # Delivery partner
    path("delivery/available/", views.DeliveryAvailableView.as_view(), name="delivery-available"),
    path("delivery/mine/", views.DeliveryMineListView.as_view(), name="delivery-mine"),
    path("delivery/summary/", views.DeliverySummaryView.as_view(), name="delivery-summary"),
    path("delivery/<str:number>/claim/", views.DeliveryActionView.as_view(action="claim")),
    path("delivery/<str:number>/release/", views.DeliveryActionView.as_view(action="release")),
    path("delivery/<str:number>/pickup/", views.DeliveryActionView.as_view(action="pickup")),
    path("delivery/<str:number>/start/", views.DeliveryActionView.as_view(action="start")),
    path("delivery/<str:number>/deliver/", views.DeliveryActionView.as_view(action="deliver")),
]
