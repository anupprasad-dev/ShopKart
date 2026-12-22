import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import Pagination from "../../components/Pagination";
import { getErrorMessage } from "../../utils/errors";
import { formatDate, formatPrice } from "../../utils/format";

export default function Available() {
  const [search, setSearch] = useState("");
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);
  const [claimed, setClaimed] = useState("");

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (term) query.set("search", term);
    api
      .get(`/delivery/available/?${query}`)
      .then((res) => setData(res.data))
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, term]);

  useEffect(load, [load]);

  const claim = async (number) => {
    setBusy(number);
    setError("");
    setClaimed("");
    try {
      await api.post(`/delivery/${number}/claim/`);
      setClaimed(number);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(null);
      load(); // the list may have changed (someone else may have taken parcels)
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <h1 className="mb-1 text-2xl font-bold">Parcels waiting for pickup</h1>
      <p className="mb-4 text-sm text-gray-500">Pick the ones near you. The customer&apos;s address is shown after you pick the parcel up.</p>

      <form onSubmit={(e) => { e.preventDefault(); setPage(1); setTerm(search.trim()); }} className="mb-4 flex max-w-sm">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="City or pincode" className="w-full rounded-l border bg-white px-3 py-1.5 text-sm" />
        <button className="rounded-r bg-brand px-4 text-sm font-semibold text-white">Search</button>
      </form>

      {claimed && (
        <p className="mb-3 rounded bg-green-50 px-3 py-2 text-sm text-green-800">
          Parcel {claimed} is yours. <Link to="/delivery" className="font-semibold underline">Open My Deliveries</Link>
        </p>
      )}
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No parcels waiting right now. Check again soon.</p>}

      <ul className="space-y-3">
        {data?.results.map((p) => (
          <li key={p.number} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-white p-4 shadow-sm">
            <div className="text-sm">
              <p className="font-semibold">{p.number}</p>
              <p>Pickup: {p.store ? `${p.store.name}, ${p.store.city} - ${p.store.pincode}` : "-"}</p>
              <p>Deliver to: {p.drop.city}, {p.drop.state} - {p.drop.pincode}</p>
              <p className="text-gray-500">
                {p.items.reduce((n, i) => n + i.quantity, 0)} item(s) &middot; Packed {formatDate(p.packed_at)} &middot; Collect {formatPrice(p.cod_amount)} in cash
              </p>
            </div>
            <button disabled={busy === p.number} onClick={() => claim(p.number)} className="rounded bg-accent px-5 py-2 text-sm font-semibold text-white disabled:opacity-50">
              Take this parcel
            </button>
          </li>
        ))}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
