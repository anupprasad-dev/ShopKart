import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import CancelBox from "../../components/CancelBox";
import Pagination from "../../components/Pagination";
import { Stars } from "../../components/Stars";
import { getErrorMessage } from "../../utils/errors";
import { formatDate } from "../../utils/format";

const FILTERS = [
  { value: "", label: "All" },
  { value: "true", label: "Visible" },
  { value: "false", label: "Hidden" },
];

export default function Reviews() {
  const [visible, setVisible] = useState("");
  const [rating, setRating] = useState("");
  const [search, setSearch] = useState("");
  const [term, setTerm] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (visible) query.set("is_visible", visible);
    if (rating) query.set("rating", rating);
    if (term) query.set("search", term);
    api
      .get(`/admin/reviews/?${query}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, visible, rating, term]);
  useEffect(load, [load]);

  const act = async (fn) => {
    setError("");
    try {
      await fn();
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <h1 className="text-2xl font-bold">Reviews</h1>
      <p className="text-sm text-gray-500">Hide reviews that break the rules (abuse, spam, personal details). A hidden review is not shown and not counted in the rating. The customer can see why it was hidden.</p>
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex gap-2">
          {FILTERS.map((f) => (
            <button key={f.value} onClick={() => { setVisible(f.value); setPage(1); }} className={`rounded-full border px-3 py-1 text-sm ${visible === f.value ? "bg-slate-900 text-white" : "bg-white"}`}>{f.label}</button>
          ))}
        </div>
        <select value={rating} onChange={(e) => { setRating(e.target.value); setPage(1); }} className="rounded border bg-white px-2 py-1 text-sm">
          <option value="">Any rating</option>
          {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} star</option>)}
        </select>
        <form onSubmit={(e) => { e.preventDefault(); setPage(1); setTerm(search.trim()); }} className="ml-auto flex">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Product, text, customer" className="rounded-l border bg-white px-3 py-1.5 text-sm" />
          <button className="rounded-r bg-slate-900 px-4 text-sm font-semibold text-white">Search</button>
        </form>
      </div>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No reviews found.</p>}

      <ul className="space-y-3">
        {data?.results.map((r) => (
          <li key={r.id} className={`space-y-2 rounded-lg p-4 shadow-sm ${r.is_visible ? "bg-white" : "bg-red-50"}`}>
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <Link to={`/products/${r.product.slug}`} className="font-semibold hover:text-brand">{r.product.name}</Link>
              <span className="text-xs text-gray-500">{r.store || "-"} &middot; {r.customer.name} ({r.customer.email}) &middot; {formatDate(r.created_at)}</span>
            </div>
            <Stars value={r.rating} />
            {r.title && <p className="font-medium">{r.title}</p>}
            {r.comment && <p className="whitespace-pre-line text-sm text-gray-700">{r.comment}</p>}
            {r.seller_reply && (
              <div className="border-l-2 pl-3 text-sm">
                <p className="text-xs font-semibold text-gray-600">Seller reply</p>
                <p className="whitespace-pre-line">{r.seller_reply}</p>
                <button onClick={() => act(() => api.delete(`/admin/reviews/${r.id}/reply/`))} className="text-xs font-medium text-red-600">Remove reply</button>
              </div>
            )}
            {!r.is_visible && <p className="text-sm font-medium text-red-700">Hidden: {r.hidden_reason}</p>}
            <div>
              {r.is_visible ? (
                <CancelBox label="Hide review" reasonRequired onConfirm={(reason) => api.post(`/admin/reviews/${r.id}/hide/`, { reason }).then(load)} />
              ) : (
                <button onClick={() => act(() => api.post(`/admin/reviews/${r.id}/unhide/`))} className="rounded border px-3 py-1 text-sm font-medium">Show again</button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
