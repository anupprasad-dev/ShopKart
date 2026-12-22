import { useCallback, useEffect, useState } from "react";
import api from "../../api/client";
import CancelBox from "../../components/CancelBox";
import OrderItems from "../../components/OrderItems";
import Pagination from "../../components/Pagination";
import StatusBadge from "../../components/StatusBadge";
import StatusTimeline from "../../components/StatusTimeline";
import { getErrorMessage } from "../../utils/errors";
import { formatDate, formatPrice } from "../../utils/format";

const FILTERS = [
  { value: "", label: "All" },
  { value: "placed", label: "New" },
  { value: "confirmed", label: "Confirmed" },
  { value: "packed", label: "Packed" },
  { value: "shipped", label: "Shipped" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

export default function SellerOrders() {
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (status) query.set("status", status);
    api
      .get(`/seller/orders/?${query}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, status]);

  useEffect(load, [load]);

  const act = async (number, action, body = {}) => {
    await api.post(`/seller/orders/${number}/${action}/`, body);
    load();
  };

  const simple = async (number, action) => {
    setBusy(number);
    setError("");
    try {
      await act(number, action);
    } catch (err) {
      setError(getErrorMessage(err));
      load();
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      <h1 className="mb-4 text-2xl font-bold">Orders</h1>
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            onClick={() => { setStatus(f.value); setPage(1); }}
            className={`rounded-full border px-3 py-1 text-sm ${status === f.value ? "bg-brand text-white" : "bg-white"}`}
          >
            {f.label}
          </button>
        ))}
      </div>
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No orders here yet.</p>}

      <ul className="space-y-4">
        {data?.results.map((o) => (
          <li key={o.number} className="space-y-3 rounded-lg bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="font-semibold">{o.number}</p>
                <p className="text-xs text-gray-500">Ordered on {formatDate(o.created_at)}</p>
                <p className="mt-1 text-sm">
                  Deliver to: <span className="font-medium">{o.customer.name}</span>, {o.customer.city}, {o.customer.state} - {o.customer.pincode}
                </p>
              </div>
              <StatusBadge status={o.status} />
            </div>
            <StatusTimeline shipment={o} />
            <OrderItems items={o.items} />
            <dl className="grid gap-1 rounded bg-gray-50 p-3 text-sm sm:grid-cols-3">
              <div><dt className="text-gray-500">Order value</dt><dd className="font-semibold">{formatPrice(o.subtotal)}</dd></div>
              <div><dt className="text-gray-500">ShopKart commission ({Number(o.commission_percent)}%)</dt><dd className="font-semibold">&minus; {formatPrice(o.commission_amount)}</dd></div>
              <div><dt className="text-gray-500">You earn</dt><dd className="font-semibold text-green-700">{formatPrice(o.seller_amount)}</dd></div>
            </dl>
            <div className="flex flex-wrap items-start gap-3">
              {o.can_confirm && (
                <button disabled={busy === o.number} onClick={() => simple(o.number, "confirm")} className="rounded bg-brand px-4 py-1.5 text-sm font-semibold text-white disabled:opacity-50">
                  Confirm order
                </button>
              )}
              {o.can_pack && (
                <button disabled={busy === o.number} onClick={() => simple(o.number, "pack")} className="rounded bg-brand px-4 py-1.5 text-sm font-semibold text-white disabled:opacity-50">
                  Mark as packed
                </button>
              )}
              {o.can_cancel && (
                <CancelBox reasonRequired onConfirm={(reason) => act(o.number, "cancel", { reason })} />
              )}
              {o.status === "packed" && (
                <p className="text-sm text-gray-500">
                  {o.delivery_partner ? `${o.delivery_partner} will pick this up soon.` : "Waiting for a delivery partner to take it."}
                </p>
              )}
              {["shipped", "out_for_delivery"].includes(o.status) && o.delivery_partner && (
                <p className="text-sm text-gray-500">Delivery partner: {o.delivery_partner}</p>
              )}
            </div>
          </li>
        ))}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
