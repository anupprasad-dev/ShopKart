import { useCallback, useEffect, useState } from "react";
import api from "../../api/client";
import Pagination from "../../components/Pagination";
import StatusBadge from "../../components/StatusBadge";
import { getErrorMessage } from "../../utils/errors";
import { formatPrice } from "../../utils/format";

const TABS = [
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

export default function ProductReview() {
  const [status, setStatus] = useState("pending");
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [rejecting, setRejecting] = useState(null); // product id being rejected
  const [reason, setReason] = useState("");

  const load = useCallback(() => {
    api
      .get(`/staff/products/?status=${status}&page=${page}&ordering=created_at`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [status, page]);

  useEffect(load, [load]);

  const approve = async (id) => {
    try {
      await api.post(`/staff/products/${id}/approve/`);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const reject = async (id) => {
    try {
      await api.post(`/staff/products/${id}/reject/`, { reason });
      setRejecting(null);
      setReason("");
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      <h1 className="mb-4 text-2xl font-bold">Product Review</h1>

      <div className="mb-4 flex gap-2">
        {TABS.map((t) => (
          <button
            key={t.value}
            onClick={() => {
              setStatus(t.value);
              setPage(1);
            }}
            className={`rounded-full border px-4 py-1 text-sm ${status === t.value ? "border-brand bg-brand text-white" : "bg-white"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {data && data.results.length === 0 && (
        <div className="rounded-lg bg-white py-14 text-center text-gray-500 shadow-sm">
          Nothing in this list.
        </div>
      )}

      <div className="space-y-4">
        {data?.results.map((p) => (
          <article key={p.id} className="rounded-lg bg-white p-4 shadow-sm">
            <div className="flex flex-wrap gap-4">
              <div className="flex w-40 shrink-0 flex-wrap gap-1">
                {p.images.length === 0 && <p className="text-xs text-red-600">No images</p>}
                {p.images.map((img) => (
                  <img key={img.id} src={img.thumb} alt="" className="h-16 w-16 rounded object-cover" />
                ))}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="font-semibold">{p.name}</h2>
                  <StatusBadge status={p.status} />
                </div>
                <p className="text-sm text-gray-500">
                  {p.category_detail.name}
                  {p.brand && ` · ${p.brand}`} · {formatPrice(p.price)} (MRP {formatPrice(p.mrp)}) · Stock {p.stock}
                </p>
                <p className="text-sm text-gray-500">
                  Seller: {p.seller_name} ({p.seller_email})
                </p>
                <p className="mt-2 line-clamp-3 whitespace-pre-line text-sm text-gray-700">{p.description}</p>
                {p.status === "rejected" && <p className="mt-1 text-sm text-red-600">Reason: {p.rejection_reason}</p>}
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2">
              {p.status !== "approved" && (
                <button onClick={() => approve(p.id)} className="rounded bg-green-600 px-4 py-1.5 text-sm font-medium text-white">
                  Approve
                </button>
              )}
              {p.status !== "rejected" && rejecting !== p.id && (
                <button
                  onClick={() => {
                    setRejecting(p.id);
                    setReason("");
                  }}
                  className="rounded border border-red-600 px-4 py-1.5 text-sm font-medium text-red-600"
                >
                  Reject
                </button>
              )}
            </div>

            {rejecting === p.id && (
              <div className="mt-3 flex flex-wrap gap-2">
                <input
                  autoFocus
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Reason for rejection (min 5 characters)"
                  maxLength={500}
                  className="min-w-0 flex-1 rounded border px-3 py-1.5 text-sm"
                />
                <button
                  disabled={reason.trim().length < 5}
                  onClick={() => reject(p.id)}
                  className="rounded bg-red-600 px-4 py-1.5 text-sm font-medium text-white disabled:opacity-50"
                >
                  Confirm reject
                </button>
                <button onClick={() => setRejecting(null)} className="px-2 text-sm text-gray-600">
                  Cancel
                </button>
              </div>
            )}
          </article>
        ))}
      </div>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
