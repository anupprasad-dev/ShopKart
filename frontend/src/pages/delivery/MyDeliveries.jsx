import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import OrderItems from "../../components/OrderItems";
import StatusBadge from "../../components/StatusBadge";
import { getErrorMessage } from "../../utils/errors";
import { formatPrice } from "../../utils/format";

const TABS = [
  { value: "active", label: "Active" },
  { value: "delivered", label: "Delivered" },
];

function Stat({ label, value }) {
  return (
    <div className="rounded-lg bg-white p-4 shadow-sm">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
    </div>
  );
}

function DeliverBox({ onSubmit, locked }) {
  const [otp, setOtp] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (locked) {
    return <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">Too many wrong codes. Please contact ShopKart support to unlock this parcel.</p>;
  }

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onSubmit(otp);
    } catch (err) {
      setError(getErrorMessage(err));
      setOtp("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-2">
      <label className="block text-sm font-medium">
        Delivery code (ask the customer)
        <input
          value={otp}
          onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
          inputMode="numeric"
          autoComplete="off"
          placeholder="6 digits"
          className="mt-1 block w-40 rounded border px-3 py-2 text-lg tracking-widest"
        />
      </label>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <button disabled={busy || otp.length !== 6} className="rounded bg-green-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
        {busy ? "Checking..." : "Confirm delivery and cash received"}
      </button>
    </form>
  );
}

export default function MyDeliveries() {
  const [tab, setTab] = useState("active");
  const [data, setData] = useState(null);
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => {
    api.get(`/delivery/mine/?status=${tab}`).then((res) => setData(res.data)).catch((err) => setError(getErrorMessage(err)));
    api.get("/delivery/summary/").then((res) => setSummary(res.data)).catch(() => {});
  }, [tab]);

  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const act = async (number, action, body) => {
    await api.post(`/delivery/${number}/${action}/`, body);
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
    <div className="mx-auto max-w-4xl space-y-4 px-4 py-6">
      <h1 className="text-2xl font-bold">My Deliveries</h1>

      {summary && (
        <div className="grid gap-3 sm:grid-cols-5">
          <Stat label={`Holding (max ${summary.max_active})`} value={summary.active} />
          <Stat label="Delivered today" value={summary.today.parcels} />
          <Stat label="Cash collected today" value={formatPrice(summary.today.cash)} />
          <Stat label="Earned today" value={formatPrice(summary.today.fees)} />
          <Stat label="Cash in your hand" value={formatPrice(summary.cash_in_hand)} />
        </div>
      )}
      {summary && Number(summary.total.cash) > 0 && (
        <p className="text-xs text-gray-500">
          All time: {summary.total.parcels} parcels, {formatPrice(summary.total.cash)} cash collected, {formatPrice(summary.total.fees)} earned. Hand the cash in your hand to ShopKart staff. They will record it and your balance goes down.
        </p>
      )}

      <div className="flex gap-2">
        {TABS.map((t) => (
          <button key={t.value} onClick={() => setTab(t.value)} className={`rounded-full border px-4 py-1 text-sm ${tab === t.value ? "bg-brand text-white" : "bg-white"}`}>
            {t.label}
          </button>
        ))}
        <Link to="/delivery/available" className="ml-auto rounded bg-accent px-4 py-1 text-sm font-semibold text-white">Find parcels</Link>
      </div>

      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">{tab === "active" ? "No parcels with you right now." : "No deliveries yet."}</p>}

      <ul className="space-y-4">
        {data?.results.map((p) => (
          <li key={p.number} className="space-y-3 rounded-lg bg-white p-5 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-semibold">{p.number}</p>
                <p className="text-sm text-gray-500">Collect {formatPrice(p.cod_amount)} in cash</p>
              </div>
              <StatusBadge status={p.status} />
            </div>

            {p.pickup && (
              <div className="rounded bg-gray-50 p-3 text-sm">
                <p className="font-semibold">Pick up from {p.pickup.store}</p>
                <p>{p.pickup.address}, {p.pickup.city}, {p.pickup.state} - {p.pickup.pincode}</p>
                <p className="text-gray-600">Phone: {p.pickup.phone}</p>
              </div>
            )}
            {p.customer ? (
              <div className="rounded bg-blue-50 p-3 text-sm">
                <p className="font-semibold">Deliver to {p.customer.full_name}</p>
                <p>{p.customer.line1}{p.customer.line2 ? `, ${p.customer.line2}` : ""}{p.customer.landmark ? `, ${p.customer.landmark}` : ""}</p>
                <p>{p.customer.city}, {p.customer.state} - {p.customer.pincode}</p>
                <p className="text-gray-600">Phone: {p.customer.phone}</p>
              </div>
            ) : (
              <p className="text-sm text-gray-600">Deliver to: {p.drop.city}, {p.drop.state} - {p.drop.pincode}{p.status === "packed" ? " (full address after pickup)" : ""}</p>
            )}

            <OrderItems items={p.items} />

            <div className="flex flex-wrap items-start gap-3">
              {p.can_pickup && (
                <button disabled={busy === p.number} onClick={() => simple(p.number, "pickup")} className="rounded bg-brand px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
                  I picked it up
                </button>
              )}
              {p.can_release && (
                <button disabled={busy === p.number} onClick={() => simple(p.number, "release")} className="rounded border px-4 py-2 text-sm font-medium">
                  Give back
                </button>
              )}
              {p.can_start && (
                <button disabled={busy === p.number} onClick={() => simple(p.number, "start")} className="rounded bg-brand px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">
                  Start delivery (customer gets the code)
                </button>
              )}
              {p.status === "out_for_delivery" && <DeliverBox locked={p.otp_locked} onSubmit={(otp) => act(p.number, "deliver", { otp })} />}
              {p.status === "delivered" && <p className="text-sm text-green-700">Cash collected {formatPrice(p.cash_collected)} &middot; you earned {formatPrice(p.partner_fee)}</p>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
