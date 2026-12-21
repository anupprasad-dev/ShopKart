import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { getErrorMessage } from "../utils/errors";
import { formatDate, formatPrice } from "../utils/format";

export default function Orders() {
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get(`/orders/?page=${page}`)
      .then((res) => setData(res.data))
      .catch((err) => setError(getErrorMessage(err)));
  }, [page]);

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <h1 className="mb-4 text-2xl font-bold">My Orders</h1>
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && data.results.length === 0 && (
        <div className="rounded-lg bg-white p-10 text-center shadow-sm">
          <p className="mb-4 text-gray-600">You have not placed any orders yet.</p>
          <Link to="/" className="rounded bg-accent px-6 py-2 font-semibold text-white">Start shopping</Link>
        </div>
      )}
      <ul className="space-y-3">
        {data?.results.map((order) => {
          const items = order.shipments.flatMap((s) => s.items);
          return (
            <li key={order.number}>
              <Link to={`/orders/${order.number}`} className="block rounded-lg bg-white p-4 shadow-sm transition hover:shadow">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">Order {order.number}</p>
                    <p className="text-xs text-gray-500">Placed on {formatDate(order.created_at)} &middot; {order.item_count} item(s)</p>
                  </div>
                  <StatusBadge status={order.status} />
                </div>
                <div className="mt-3 flex items-center gap-2">
                  {items.slice(0, 5).map((item) => (
                    <div key={item.id} className="h-12 w-12 overflow-hidden rounded bg-gray-100">
                      {item.image && <img src={item.image} alt="" className="h-full w-full object-cover" />}
                    </div>
                  ))}
                  {items.length > 5 && <span className="text-sm text-gray-500">+{items.length - 5} more</span>}
                  <span className="ml-auto font-semibold">
                    {order.status === "cancelled" ? "Cancelled" : formatPrice(order.payable_amount)}
                  </span>
                </div>
              </Link>
            </li>
          );
        })}
      </ul>
      {data && <Pagination page={page} count={data.count} onChange={setPage} />}
    </div>
  );
}
