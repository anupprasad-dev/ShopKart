import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useShop } from "../context/ShopContext";

const ROLE_LABEL = {
  customer: "Customer",
  seller: "Seller",
  delivery: "Delivery Partner",
  staff: "Staff",
  admin: "Admin",
};

export default function Navbar() {
  const { user, logout } = useAuth();
  const { cartCount } = useShop();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  const onSearch = (e) => {
    e.preventDefault();
    const q = query.trim();
    navigate(q ? `/?search=${encodeURIComponent(q)}` : "/");
  };

  return (
    <header className="bg-brand text-white">
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2">
        <Link to="/" className="text-xl font-bold italic">
          Shop<span className="text-yellow-300">Kart</span>
        </Link>

        <form onSubmit={onSearch} className="order-last flex w-full flex-1 sm:order-none sm:w-auto">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search for products, brands and more"
            className="w-full rounded-l bg-white px-3 py-1.5 text-sm text-gray-900 outline-none"
          />
          <button className="rounded-r bg-accent px-4 text-sm font-semibold">Search</button>
        </form>

        <div className="ml-auto flex items-center gap-4 text-sm">
          {user?.role === "seller" && (
            <>
              <Link to="/seller/products" className="hover:underline">My Products</Link>
              <Link to="/seller/orders" className="hover:underline">Orders</Link>
              <Link to="/seller/reviews" className="hover:underline">Reviews</Link>
              <Link to="/seller/earnings" className="hover:underline">Earnings</Link>
              <Link to="/seller/store" className="hover:underline">My Store</Link>
            </>
          )}
          {user?.role === "delivery" && (
            <>
              <Link to="/delivery" className="hover:underline">My Deliveries</Link>
              <Link to="/delivery/available" className="hover:underline">Find Parcels</Link>
            </>
          )}
          {user?.role === "customer" && (
            <>
              <Link to="/orders" className="hover:underline">My Orders</Link>
              <Link to="/wishlist" className="hover:underline">Wishlist</Link>
              <Link to="/cart" className="relative rounded bg-white/20 px-3 py-1 font-medium hover:bg-white/30">
                Cart
                {cartCount > 0 && (
                  <span className="ml-1.5 rounded-full bg-accent px-1.5 text-xs font-bold">{cartCount}</span>
                )}
              </Link>
            </>
          )}
          {(user?.role === "staff" || user?.role === "admin") && (
            <Link to="/admin" className="rounded bg-white/20 px-3 py-1 font-medium hover:bg-white/30">Admin Panel</Link>
          )}
          {user ? (
            <>
              <span className="hidden sm:inline">
                {user.full_name}{" "}
                <span className="ml-1 rounded bg-white/20 px-2 py-0.5 text-xs">{ROLE_LABEL[user.role]}</span>
              </span>
              <Link to="/profile" className="hover:underline">Profile</Link>
              <button onClick={onLogout} className="rounded bg-white px-3 py-1 font-medium text-brand">
                Logout
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="hover:underline">Login</Link>
              <Link to="/register" className="rounded bg-white px-3 py-1 font-medium text-brand">Sign up</Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}
