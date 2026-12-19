import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import Pagination from "../../components/Pagination";
import StatusBadge from "../../components/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";
import { formatPrice } from "../../utils/format";

const FILTERS = [
  { value: "", label: "All" },
  { value: "pending", label: "Pending review" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

export default function SellerProducts() {
  const { user } = useAuth();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [storeReady, setStoreReady] = useState(null); // null = still checking

  useEffect(() => {
    if (!user.is_approved) return;
    api
      .get("/seller/store/")
      .then((res) => setStoreReady(res.data.is_complete))
      .catch(() => setStoreReady(false));
  }, [user.is_approved]);

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (status) query.set("status", status);
    api
      .get(`/seller/products/?${query}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, status]);

  useEffect(load, [load]);

  const toggleActive = async (product) => {
    try {
      await api.patch(`/seller/products/${product.id}/`, { is_active: !product.is_active });
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">My Products</h1>
        {user.is_approved && storeReady && (
          <Link to="/seller/products/new" className="rounded bg-accent px-4 py-2 font-semibold text-white">
            + Add product
          </Link>
        )}
      </div>

      {user.is_approved && storeReady === false && (
        <p className="mb-4 rounded bg-yellow-50 px-4 py-3 text-sm text-yellow-800">
          Set up your store first (name, pickup address and phone) to start adding products.{" "}
          <Link to="/seller/store" className="font-semibold underline">Set up my store</Link>
        </p>
      )}

      {!user.is_approved && (
        <p className="mb-4 rounded bg-yellow-50 px-4 py-3 text-sm text-yellow-800">
          Your seller account is waiting for approval from the ShopKart team. You can add products
          once it is approved.
        </p>
      )}

      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            onClick={() => {
              setStatus(f.value);
              setPage(1);
            }}
            className={`rounded-full border px-3 py-1 text-sm ${status === f.value ? "border-brand bg-brand text-white" : "bg-white"}`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {error && user.is_approved && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      {data && data.results.length === 0 && (
        <div className="rounded-lg bg-white py-14 text-center text-gray-500 shadow-sm">
          No products here yet.
        </div>
      )}

      {data && data.results.length > 0 && (
        <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-gray-50 text-gray-600">
              <tr>
                <th className="p-3">Product</th>
                <th className="p-3">Price</th>
                <th className="p-3">Stock</th>
                <th className="p-3">Review status</th>
                <th className="p-3">Visible</th>
                <th className="p-3"></th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((p) => (
                <tr key={p.id} className="border-b last:border-0 align-top">
                  <td className="p-3">
                    <div className="flex items-center gap-3">
                      <div className="h-12 w-12 shrink-0 overflow-hidden rounded bg-gray-100">
                        {p.images[0] && <img src={p.images[0].thumb} alt="" className="h-full w-full object-cover" />}
                      </div>
                      <div>
                        <p className="font-medium">{p.name}</p>
                        <p className="text-xs text-gray-500">{p.category_detail.name}</p>
                      </div>
                    </div>
                  </td>
                  <td className="p-3">{formatPrice(p.price)}</td>
                  <td className="p-3">{p.stock}</td>
                  <td className="p-3">
                    <StatusBadge status={p.status} />
                    {p.status === "rejected" && p.rejection_reason && (
                      <p className="mt-1 max-w-xs text-xs text-red-600">Reason: {p.rejection_reason}</p>
                    )}
                    {p.images.length === 0 && (
                      <p className="mt-1 text-xs text-gray-500">Add at least one image</p>
                    )}
                  </td>
                  <td className="p-3">
                    <button
                      onClick={() => toggleActive(p)}
                      className={`rounded px-2 py-1 text-xs font-medium ${p.is_active ? "bg-green-100 text-green-700" : "bg-gray-200 text-gray-600"}`}
                    >
                      {p.is_active ? "Visible" : "Hidden"}
                    </button>
                  </td>
                  <td className="p-3">
                    <Link to={`/seller/products/${p.id}/edit`} className="font-medium text-brand">
                      Edit
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
