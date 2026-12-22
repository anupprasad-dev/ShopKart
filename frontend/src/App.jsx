import { Route, Routes } from "react-router-dom";
import AdminLayout from "./components/admin/AdminLayout.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import StoreLayout from "./components/StoreLayout.jsx";
import Addresses from "./pages/Addresses.jsx";
import Cart from "./pages/Cart.jsx";
import Checkout from "./pages/Checkout.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import OrderDetail from "./pages/OrderDetail.jsx";
import Orders from "./pages/Orders.jsx";
import ProductDetail from "./pages/ProductDetail.jsx";
import Profile from "./pages/Profile.jsx";
import Register from "./pages/Register.jsx";
import Unauthorized from "./pages/Unauthorized.jsx";
import Wishlist from "./pages/Wishlist.jsx";
import Available from "./pages/delivery/Available.jsx";
import MyDeliveries from "./pages/delivery/MyDeliveries.jsx";
import Categories from "./pages/admin/Categories.jsx";
import Dashboard from "./pages/admin/Dashboard.jsx";
import Cash from "./pages/admin/Cash.jsx";
import AdminOrders from "./pages/admin/Orders.jsx";
import Payouts from "./pages/admin/Payouts.jsx";
import ProductReview from "./pages/admin/ProductReview.jsx";
import Reports from "./pages/admin/Reports.jsx";
import AdminReviews from "./pages/admin/Reviews.jsx";
import Users from "./pages/admin/Users.jsx";
import Earnings from "./pages/seller/Earnings.jsx";
import SellerReviews from "./pages/seller/Reviews.jsx";
import ProductForm from "./pages/seller/ProductForm.jsx";
import SellerOrders from "./pages/seller/SellerOrders.jsx";
import SellerProducts from "./pages/seller/SellerProducts.jsx";
import StoreProfile from "./pages/seller/StoreProfile.jsx";
import StorePage from "./pages/StorePage.jsx";

const customer = (element) => <ProtectedRoute roles={["customer"]}>{element}</ProtectedRoute>;
const delivery = (element) => <ProtectedRoute roles={["delivery"]}>{element}</ProtectedRoute>;
const seller = (element) => <ProtectedRoute roles={["seller"]}>{element}</ProtectedRoute>;

export default function App() {
  return (
    <Routes>
      {/* Store (top navbar layout) */}
      <Route element={<StoreLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/products/:slug" element={<ProductDetail />} />
        <Route path="/store/:slug" element={<StorePage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/unauthorized" element={<Unauthorized />} />

        {/* Any logged in user */}
        <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />

        {/* Customer */}
        <Route path="/cart" element={customer(<Cart />)} />
        <Route path="/wishlist" element={customer(<Wishlist />)} />
        <Route path="/account/addresses" element={customer(<Addresses />)} />
        <Route path="/checkout" element={customer(<Checkout />)} />
        <Route path="/orders" element={customer(<Orders />)} />
        <Route path="/orders/:number" element={customer(<OrderDetail />)} />

        {/* Seller */}
        <Route path="/seller/store" element={seller(<StoreProfile />)} />
        <Route path="/seller/products" element={seller(<SellerProducts />)} />
        <Route path="/seller/products/new" element={seller(<ProductForm />)} />
        <Route path="/seller/products/:id/edit" element={seller(<ProductForm />)} />
        <Route path="/seller/orders" element={seller(<SellerOrders />)} />
        <Route path="/seller/earnings" element={seller(<Earnings />)} />
        <Route path="/seller/reviews" element={seller(<SellerReviews />)} />

        {/* Delivery partner */}
        <Route path="/delivery" element={delivery(<MyDeliveries />)} />
        <Route path="/delivery/available" element={delivery(<Available />)} />
      </Route>

      {/* Admin Panel (separate sidebar layout). Staff and Admin only. */}
      <Route
        path="/admin"
        element={
          <ProtectedRoute roles={["staff", "admin"]}>
            <AdminLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="users" element={<Users />} />
        <Route path="orders" element={<AdminOrders />} />
        <Route path="cash" element={<Cash />} />
        <Route path="payouts" element={<Payouts />} />
        <Route path="reports" element={<Reports />} />
        <Route path="reviews" element={<AdminReviews />} />
        <Route path="products" element={<ProductReview />} />
        <Route path="categories" element={<Categories />} />
      </Route>
    </Routes>
  );
}
