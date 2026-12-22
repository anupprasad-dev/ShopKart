import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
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
  { value: "placed", label: "Placed" },
  { value: "confirmed", label: "Confirmed" },
  { value: "packed", label: "Packed" },
  { value: "shipped", label: "Shipped" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

export default function Orders() {
  const [params] = useSearchParams();
  const [status, setStatus] = useState(params.get("status") || "");
  const [search, setSearch] = useState("");
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(null);

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (status) query.set("status", status);
    if (term) query.set("search", term);
    api
      .get(`/admin/orders/?${query}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, status, term]);

  useEffect(load, [load]);

  const cancel = async (number, reason) => {
    await api.post(`/admin/orders/${number}/cancel/`, { reason });
    load();
  };

  const resetOtp = async (number) => {
    setError("");
    try {
      await api.post(`/admin/orders/${number}/reset-otp/`);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const onSearch = (e) => {
    e.preventDefault();
    setPage(1);
    setTerm(search.trim());
  };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <h1 className="text-2xl font-bold">Orders</h1>
      <p className="text-sm text-gray-500">Each row is one seller&apos;s package. An order with items from two sellers shows two rows.</p>

      <div className="flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => { setStatus(f.value); setPage(1); }}
              className={`rounded-full border px-3 py-1 text-sm ${status === f.value ? "bg-slate-900 text-white" : "bg-white"}`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <form onSubmit={onSearch} className="ml-auto flex">
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Order no, email, name"
            className="rounded-l border bg-white px-3 py-1.5 text-sm"
          />
          <button className="rounded-r bg-slate-900 px-4 text-sm font-semibold text-white">Search</button>
        </form>
      </div>

      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No orders found.</p>}

      <ul className="space-y-3">
        {data?.results.map((o) => {
          const expanded = open === o.number;
          return (
            <li key={o.number} className="rounded-lg bg-white p-4 shadow-sm">
              <button onClick={() => setOpen(expanded ? null : o.number)} className="flex w-full flex-wrap items-center justify-between gap-2 text-left">
                <div>
                  <p className="font-semibold">{o.number}</p>
                  <p className="text-xs text-gray-500">
                    {formatDate(o.created_at)} &middot; {o.customer.name} &middot; sold by {o.seller.store?.name || o.seller.email}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-semibold">{formatPrice(o.subtotal)}</span>
                  <StatusBadge status={o.status} />
                </div>
              </button>

              {expanded && (
                <div className="mt-4 space-y-3 border-t pt-4">
                  <StatusTimeline shipment={o} />
                  <OrderItems items={o.items} />
                  <div className="grid gap-4 text-sm md:grid-cols-3">
                    <div>
                      <p className="font-semibold">Customer</p>
                      <p>{o.customer.name}</p>
                      <p className="text-gray-500">{o.customer.email}</p>
                    </div>
                    <div>
                      <p className="font-semibold">Delivery address</p>
                      <p>{o.address.full_name}, {o.address.phone}</p>
                      <p>{o.address.line1}{o.address.line2 ? `, ${o.address.line2}` : ""}</p>
                      <p>{o.address.city}, {o.address.state} - {o.address.pincode}</p>
                    </div>
                    <div>
                      <p className="font-semibold">Money</p>
                      <p>Sale: {formatPrice(o.subtotal)}</p>
                      <p>Commission ({Number(o.commission_percent)}%): {formatPrice(o.commission_amount)}</p>
                      <p>Seller gets: {formatPrice(o.seller_amount)}</p>
                    </div>
                  </div>
                  <p className="text-sm">
                    <span className="font-semibold">Delivery partner:</span>{" "}
                    {o.delivery_partner ? `${o.delivery_partner.name} (${o.delivery_partner.email}${o.delivery_partner.phone ? `, ${o.delivery_partner.phone}` : ""})` : "not assigned yet"}
                    {o.cash_collected !== null && ` · cash collected ${formatPrice(o.cash_collected)}`}
                  </p>
                  {o.can_reset_otp && (
                    <p className="flex flex-wrap items-center gap-3 text-sm">
                      <span>Wrong delivery codes entered: {o.otp_attempts}</span>
                      <button onClick={() => resetOtp(o.number)} className="rounded border px-3 py-1 font-medium">
                        Issue new delivery code and unlock
                      </button>
                    </p>
                  )}
                  {o.can_cancel && <CancelBox reasonRequired label="Cancel this package" onConfirm={(reason) => cancel(o.number, reason)} />}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
