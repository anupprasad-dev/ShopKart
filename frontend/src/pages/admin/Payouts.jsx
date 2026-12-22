import { useCallback, useEffect, useState } from "react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";
import { formatDate, formatPrice } from "../../utils/format";

function History({ id }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    api.get(`/admin/payouts/${id}/`).then((res) => setRows(res.data.payouts)).catch(() => setRows([]));
  }, [id]);
  if (!rows) return <p className="text-sm text-gray-500">Loading...</p>;
  if (rows.length === 0) return <p className="text-sm text-gray-500">No payouts yet.</p>;
  return (
    <ul className="space-y-1 text-sm">
      {rows.map((p) => (
        <li key={p.id}>{formatDate(p.created_at)} - {formatPrice(p.amount)} · ref {p.reference} · by {p.paid_by || "-"}{p.note ? ` (${p.note})` : ""}</li>
      ))}
    </ul>
  );
}

function PayForm({ seller, onDone }) {
  const [amount, setAmount] = useState(String(seller.balance));
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post(`/admin/payouts/${seller.id}/`, { amount, reference, note });
      onDone();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-2 text-sm">
      <label className="font-medium">Amount paid (Rs)
        <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" required className="mt-1 block w-32 rounded border px-2 py-1.5 font-normal" />
      </label>
      <label className="font-medium">Bank reference (UTR)
        <input value={reference} maxLength={50} onChange={(e) => setReference(e.target.value)} required className="mt-1 block w-48 rounded border px-2 py-1.5 font-normal" />
      </label>
      <label className="font-medium">Note (optional)
        <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} className="mt-1 block w-48 rounded border px-2 py-1.5 font-normal" />
      </label>
      <button disabled={busy} className="rounded bg-slate-900 px-4 py-1.5 font-semibold text-white disabled:opacity-50">{busy ? "Saving..." : "Record payout"}</button>
      {error && <p className="w-full text-red-700">{error}</p>}
    </form>
  );
}

export default function Payouts() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(null);

  const load = useCallback(() => {
    api.get("/admin/payouts/").then((res) => setData(res.data)).catch((err) => setError(getErrorMessage(err)));
  }, []);
  useEffect(load, [load]);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <h1 className="text-2xl font-bold">Seller payouts</h1>
      <p className="text-sm text-gray-500">
        Sellers are owed the sale amount minus ShopKart&apos;s commission for delivered orders. Transfer the money from your bank, then record it here with the bank reference.
        {user.role !== "admin" && " Only an Admin can record a payout."}
      </p>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && (
        <>
          <p className="rounded bg-yellow-50 px-3 py-2 text-sm font-medium text-yellow-900">Total still to pay: {formatPrice(data.total_balance)}</p>
          {data.sellers.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No delivered orders yet.</p>}
          <ul className="space-y-3">
            {data.sellers.map((s) => (
              <li key={s.id} className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="text-sm">
                    <p className="font-semibold">{s.store || s.name}</p>
                    <p className="text-xs text-gray-500">{s.email}</p>
                    {s.bank ? (
                      <p className="mt-1">{s.bank.holder} · {s.bank.bank} · A/C {s.bank.account} · IFSC {s.bank.ifsc}</p>
                    ) : (
                      <p className="mt-1 font-medium text-red-600">Bank details not added yet</p>
                    )}
                  </div>
                  <dl className="flex gap-5 text-sm">
                    <div><dt className="text-gray-500">Earned</dt><dd className="font-semibold">{formatPrice(s.earned)}</dd></div>
                    <div><dt className="text-gray-500">Paid</dt><dd className="font-semibold">{formatPrice(s.paid)}</dd></div>
                    <div><dt className="text-gray-500">To pay</dt><dd className="font-bold text-red-600">{formatPrice(s.balance)}</dd></div>
                  </dl>
                </div>
                {user.role === "admin" && s.bank && Number(s.balance) > 0 && <PayForm seller={s} onDone={() => { load(); setOpen(s.id); }} />}
                <button onClick={() => setOpen(open === s.id ? null : s.id)} className="text-sm font-medium text-brand">{open === s.id ? "Hide history" : "Show history"}</button>
                {open === s.id && <History key={`${s.id}-${s.paid}`} id={s.id} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
