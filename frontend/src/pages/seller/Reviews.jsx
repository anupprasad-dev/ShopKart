import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import Pagination from "../../components/Pagination";
import { Stars } from "../../components/Stars";
import { getErrorMessage } from "../../utils/errors";
import { formatDate } from "../../utils/format";

const FILTERS = [
  { value: "", label: "All" },
  { value: "false", label: "Not answered" },
  { value: "true", label: "Answered" },
];

function ReplyBox({ review, onDone }) {
  const [text, setText] = useState(review.seller_reply || "");
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post(`/seller/reviews/${review.id}/reply/`, { reply: text });
      setOpen(false);
      onDone();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    try {
      await api.delete(`/seller/reviews/${review.id}/reply/`);
      onDone();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  if (!open) {
    return (
      <div className="space-y-1 text-sm">
        {review.seller_reply && (
          <div className="border-l-2 pl-3">
            <p className="text-xs font-semibold text-gray-600">Your reply</p>
            <p className="whitespace-pre-line">{review.seller_reply}</p>
          </div>
        )}
        <div className="flex gap-3">
          <button onClick={() => setOpen(true)} className="font-medium text-brand">{review.seller_reply ? "Edit reply" : "Reply"}</button>
          {review.seller_reply && <button onClick={remove} className="font-medium text-red-600">Remove reply</button>}
        </div>
        {error && <p className="text-red-700">{error}</p>}
      </div>
    );
  }
  return (
    <form onSubmit={save} className="space-y-2 text-sm">
      <textarea value={text} maxLength={500} rows={3} onChange={(e) => setText(e.target.value)} className="w-full rounded border px-3 py-2" placeholder="Write a polite, helpful reply. Everyone can see it." />
      {error && <p className="text-red-700">{error}</p>}
      <div className="flex gap-2">
        <button disabled={busy} className="rounded bg-brand px-4 py-1.5 font-semibold text-white disabled:opacity-50">{busy ? "Saving..." : "Post reply"}</button>
        <button type="button" onClick={() => setOpen(false)} className="rounded border px-4 py-1.5">Cancel</button>
      </div>
    </form>
  );
}

export default function SellerReviews() {
  const [replied, setReplied] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (replied) query.set("replied", replied);
    api
      .get(`/seller/reviews/?${query}`)
      .then((res) => setData(res.data))
      .catch((err) => setError(getErrorMessage(err)));
  }, [page, replied]);
  useEffect(load, [load]);

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <h1 className="mb-4 text-2xl font-bold">Customer reviews</h1>
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button key={f.value} onClick={() => { setReplied(f.value); setPage(1); }} className={`rounded-full border px-3 py-1 text-sm ${replied === f.value ? "bg-brand text-white" : "bg-white"}`}>
            {f.label}
          </button>
        ))}
      </div>
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && <p className="rounded-lg bg-white p-8 text-center text-gray-500 shadow-sm">No reviews here yet.</p>}
      <ul className="space-y-3">
        {data?.results.map((r) => (
          <li key={r.id} className="space-y-2 rounded-lg bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Link to={`/products/${r.product.slug}`} className="font-semibold hover:text-brand">{r.product.name}</Link>
              <span className="text-xs text-gray-500">{r.reviewer} &middot; {formatDate(r.created_at)}</span>
            </div>
            <Stars value={r.rating} />
            {r.title && <p className="font-medium">{r.title}</p>}
            {r.comment && <p className="whitespace-pre-line text-sm text-gray-700">{r.comment}</p>}
            <ReplyBox key={`${r.id}-${r.seller_replied_at}`} review={r} onDone={load} />
          </li>
        ))}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
