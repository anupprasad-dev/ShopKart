import { useCallback, useEffect, useState } from "react";
import api from "../../api/client";
import { getErrorMessage } from "../../utils/errors";
import { formatDate, formatPrice } from "../../utils/format";

function History({ id }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    api.get(`/admin/cash/${id}/deposits/`).then((res) => setRows(res.data.deposits)).catch(() => setRows([]));
  }, [id]);
  if (!rows) return <p className="text-sm text-gray-500">Loading...</p>;
  if (rows.length === 0) return <p className="text-sm text-gray-500">No deposits recorded yet.</p>;
  return (
    <ul className="space-y-1 text-sm">
      {rows.map((d) => (
        <li key={d.id}>{formatDate(d.created_at)} - {formatPrice(d.amount)} received by {d.recorded_by || "-"}{d.note ? ` (${d.note})` : ""}</li>
      ))}
    </ul>
  );
}

function DepositForm({ partner, onDone }) {
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post(`/admin/cash/${partner.id}/deposits/`, { amount, note });
      setAmount("");
      setNote("");
      onDone();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-2 text-sm">
      <label className="font-medium">Cash received (Rs)
        <input value={amount} onChange={(e) => setAmount(e.target.value)} inputMode="decimal" required className="mt-1 block w-32 rounded border px-2 py-1.5 font-normal" />
      </label>
      <label className="font-medium">Note (optional)
        <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} className="mt-1 block w-56 rounded border px-2 py-1.5 font-normal" />
      </label>
      <button disabled={busy} className="rounded bg-slate-900 px-4 py-1.5 font-semibold text-white disabled:opacity-50">{busy ? "Saving..." : "Record deposit"}</button>
      {error && <p className="w-full text-red-700">{error}</p>}
    </form>
  );
}

export default function Cash() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(null);

  const load = useCallback(() => {
    api.get("/admin/cash/").then((res) => setData(res.data)).catch((err) => setError(getErrorMessage(err)));
  }, []);
  useEffect(load, [load]);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <h1 className="text-2xl font-bold">Cash from delivery partners</h1>
      <p className="text-sm text-gray-500">Partners collect cash on delivery. When a partner hands the cash to ShopKart, record it here. You cannot record more than the partner holds.</p>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && (
        <>
          <p className="rounded bg-yellow-50 px-3 py-2 text-sm font-medium text-yellow-900">Total cash still with partners: {formatPrice(data.total_balance)}</p>
          {data.partners.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No cash collected yet.</p>}
          <ul className="space-y-3">
            {data.partners.map((p) => (
              <li key={p.id} className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">{p.name}</p>
                    <p className="text-xs text-gray-500">{p.email}{p.phone ? ` · ${p.phone}` : ""}</p>
                  </div>
                  <dl className="flex gap-5 text-sm">
                    <div><dt className="text-gray-500">Collected</dt><dd className="font-semibold">{formatPrice(p.collected)}</dd></div>
                    <div><dt className="text-gray-500">Handed over</dt><dd className="font-semibold">{formatPrice(p.deposited)}</dd></div>
                    <div><dt className="text-gray-500">In hand</dt><dd className={`font-bold ${Number(p.balance) > 0 ? "text-red-600" : "text-green-700"}`}>{formatPrice(p.balance)}</dd></div>
                  </dl>
                </div>
                {Number(p.balance) > 0 && <DepositForm partner={p} onDone={() => { load(); setOpen(p.id); }} />}
                <button onClick={() => setOpen(open === p.id ? null : p.id)} className="text-sm font-medium text-brand">{open === p.id ? "Hide history" : "Show history"}</button>
                {open === p.id && <History key={`${p.id}-${p.deposited}`} id={p.id} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
