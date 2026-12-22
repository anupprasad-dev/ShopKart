import { useCallback, useEffect, useState } from "react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../utils/errors";
import { formatDate } from "../utils/format";
import Pagination from "./Pagination";
import { StarInput, Stars } from "./Stars";

function ReviewForm({ slug, existing, onSaved, onCancel }) {
  const [rating, setRating] = useState(existing?.rating || 0);
  const [title, setTitle] = useState(existing?.title || "");
  const [comment, setComment] = useState(existing?.comment || "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    if (!rating) return setError("Please choose a star rating.");
    setBusy(true);
    setError("");
    try {
      if (existing) await api.patch(`/reviews/${existing.id}/`, { rating, title, comment });
      else await api.post(`/products/${slug}/reviews/`, { rating, title, comment });
      onSaved();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border bg-gray-50 p-4">
      <StarInput value={rating} onChange={setRating} />
      <input value={title} maxLength={100} onChange={(e) => setTitle(e.target.value)} placeholder="Title (optional)" className="w-full rounded border bg-white px-3 py-2 text-sm" />
      <textarea value={comment} maxLength={1000} rows={4} onChange={(e) => setComment(e.target.value)} placeholder="Tell others what you think (optional)" className="w-full rounded border bg-white px-3 py-2 text-sm" />
      {error && <p className="text-sm text-red-700">{error}</p>}
      <div className="flex gap-2">
        <button disabled={busy} className="rounded bg-accent px-5 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? "Saving..." : existing ? "Save changes" : "Submit review"}</button>
        {onCancel && <button type="button" onClick={onCancel} className="rounded border bg-white px-4 py-2 text-sm">Cancel</button>}
      </div>
    </form>
  );
}

// All reviews of a product, plus the form for customers who received it.
export default function ReviewsSection({ slug, onSummary }) {
  const { user } = useAuth();
  const isCustomer = user?.role === "customer";
  const [page, setPage] = useState(1);
  const [star, setStar] = useState("");
  const [data, setData] = useState(null);
  const [mine, setMine] = useState(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState("");

  const loadList = useCallback(() => {
    const query = new URLSearchParams({ page });
    if (star) query.set("rating", star);
    api
      .get(`/products/${slug}/reviews/?${query}`)
      .then((res) => {
        setData(res.data);
        onSummary?.(res.data.summary);
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [slug, page, star, onSummary]);

  const loadMine = useCallback(() => {
    if (!isCustomer) return;
    api.get(`/products/${slug}/reviews/mine/`).then((res) => setMine(res.data)).catch(() => {});
  }, [slug, isCustomer]);

  useEffect(loadList, [loadList]);
  useEffect(loadMine, [loadMine]);

  const saved = () => {
    setEditing(false);
    loadList();
    loadMine();
  };

  const remove = async () => {
    if (!window.confirm("Delete your review?")) return;
    try {
      await api.delete(`/reviews/${mine.review.id}/`);
      saved();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const summary = data?.summary;
  return (
    <section id="reviews" className="mt-6 rounded-lg bg-white p-6 shadow-sm">
      <h2 className="mb-4 text-xl font-bold">Ratings and reviews</h2>
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      {summary && summary.count > 0 ? (
        <div className="mb-5 flex flex-wrap items-center gap-8">
          <div className="text-center">
            <p className="text-4xl font-bold">{Number(summary.average).toFixed(1)}</p>
            <Stars value={summary.average} size="text-xl" />
            <p className="mt-1 text-xs text-gray-500">{summary.count} review{summary.count > 1 ? "s" : ""}</p>
          </div>
          <ul className="min-w-56 flex-1 space-y-1 text-sm">
            {["5", "4", "3", "2", "1"].map((s) => (
              <li key={s}>
                <button onClick={() => { setStar(star === s ? "" : s); setPage(1); }} className={`flex w-full items-center gap-2 ${star === s ? "font-bold" : ""}`}>
                  <span className="w-8 text-left">{s} &#9733;</span>
                  <span className="h-2 flex-1 overflow-hidden rounded bg-gray-200">
                    <span className="block h-full bg-yellow-500" style={{ width: `${(summary.breakdown[s] / summary.count) * 100}%` }} />
                  </span>
                  <span className="w-8 text-right text-gray-500">{summary.breakdown[s]}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        data && <p className="mb-4 text-sm text-gray-500">No reviews yet.</p>
      )}

      {isCustomer && mine && (
        <div className="mb-5">
          {mine.can_review && !editing && (
            <button onClick={() => setEditing(true)} className="rounded border border-brand px-4 py-2 text-sm font-semibold text-brand">Write a review</button>
          )}
          {!mine.can_review && !mine.review && (
            <p className="text-sm text-gray-500">You can review this product after it has been delivered to you.</p>
          )}
          {(editing && (mine.can_review || mine.review)) && (
            <ReviewForm slug={slug} existing={mine.review} onSaved={saved} onCancel={() => setEditing(false)} />
          )}
          {mine.review && !editing && (
            <div className="rounded-lg border border-brand/30 bg-blue-50 p-4 text-sm">
              <p className="mb-1 font-semibold">Your review</p>
              <Stars value={mine.review.rating} />
              {mine.review.title && <p className="font-medium">{mine.review.title}</p>}
              {mine.review.comment && <p className="whitespace-pre-line text-gray-700">{mine.review.comment}</p>}
              {!mine.review.is_visible && <p className="mt-1 font-medium text-red-600">Hidden by ShopKart: {mine.review.hidden_reason}</p>}
              <div className="mt-2 flex gap-3">
                <button onClick={() => setEditing(true)} className="font-medium text-brand">Edit</button>
                <button onClick={remove} className="font-medium text-red-600">Delete</button>
              </div>
            </div>
          )}
        </div>
      )}

      {data && data.results.length === 0 && summary?.count > 0 && <p className="text-sm text-gray-500">No reviews with this rating.</p>}
      <ul className="divide-y">
        {data?.results.map((r) => (
          <li key={r.id} className="space-y-1 py-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <Stars value={r.rating} />
              {r.title && <span className="font-semibold">{r.title}</span>}
            </div>
            {r.comment && <p className="whitespace-pre-line text-gray-700">{r.comment}</p>}
            <p className="text-xs text-gray-500">{r.reviewer} &middot; Verified buyer &middot; {formatDate(r.created_at)}</p>
            {r.seller_reply && (
              <div className="ml-4 mt-2 border-l-2 pl-3">
                <p className="text-xs font-semibold text-gray-600">Reply from the seller</p>
                <p className="whitespace-pre-line text-gray-700">{r.seller_reply}</p>
              </div>
            )}
          </li>
        ))}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </section>
  );
}
