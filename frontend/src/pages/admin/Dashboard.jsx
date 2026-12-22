import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";
import { formatPrice } from "../../utils/format";

function Card({ label, value, to, highlight }) {
  const body = (
    <div
      className={`rounded-lg p-4 shadow-sm ${
        highlight && value > 0 ? "bg-yellow-50 ring-1 ring-yellow-300" : "bg-white"
      }`}
    >
      <p className="text-sm text-gray-500">{label}</p>
      <p className="mt-1 text-3xl font-bold">{value}</p>
    </div>
  );
  return to ? <Link to={to} className="block transition hover:-translate-y-0.5">{body}</Link> : body;
}

export default function Dashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/admin/stats/")
      .then((res) => setStats(res.data))
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold">Welcome, {user.full_name}</h1>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!stats && !error && <p className="text-gray-500">Loading...</p>}

      {stats && (
        <>
          <section>
            <h2 className="mb-2 font-semibold">Needs your attention</h2>
            <div className="grid gap-4 sm:grid-cols-3">
              <Card
                highlight
                label="Sellers waiting for approval"
                value={stats.pending_approvals.sellers}
                to="/admin/users?role=seller&is_approved=false"
              />
              <Card
                highlight
                label="Delivery partners waiting for approval"
                value={stats.pending_approvals.delivery}
                to="/admin/users?role=delivery&is_approved=false"
              />
              <Card highlight label="Products to review" value={stats.products.pending} to="/admin/products" />
            </div>
          </section>

          <section>
            <h2 className="mb-2 font-semibold">Orders</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <Card highlight label="New (not yet confirmed)" value={stats.orders.to_confirm} to="/admin/orders" />
              <Card highlight label="Packed, waiting for a delivery partner" value={stats.orders.to_assign} to="/admin/orders?status=packed" />
              <Card label="In progress" value={stats.orders.in_progress} to="/admin/orders" />
              <Card label="Delivered" value={stats.orders.delivered} to="/admin/orders" />
              <Card label="Cancelled" value={stats.orders.cancelled} to="/admin/orders" />
            </div>
            <p className="mt-2 text-sm text-gray-600">
              Delivered sales: {formatPrice(stats.orders.sales)} &middot; ShopKart commission earned: {formatPrice(stats.orders.commission)}
            </p>
          </section>

          <section>
            <h2 className="mb-2 font-semibold">People</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card label="Customers" value={stats.users.customers} to="/admin/users?role=customer" />
              <Card label="Sellers" value={stats.users.sellers} to="/admin/users?role=seller" />
              <Card label="Delivery partners" value={stats.users.delivery} to="/admin/users?role=delivery" />
              {user.role === "admin" && (
                <Card label="Staff" value={stats.users.staff} to="/admin/users?role=staff" />
              )}
            </div>
          </section>

          <section>
            <h2 className="mb-2 font-semibold">Products</h2>
            <div className="grid gap-4 sm:grid-cols-3">
              <Card label="Live (approved)" value={stats.products.approved} />
              <Card label="Pending review" value={stats.products.pending} to="/admin/products" />
              <Card label="Rejected" value={stats.products.rejected} />
            </div>
          </section>
        </>
      )}
    </div>
  );
}
