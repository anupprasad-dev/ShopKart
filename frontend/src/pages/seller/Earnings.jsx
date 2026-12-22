import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import { getErrorMessage } from "../../utils/errors";
import { formatDate, formatPrice } from "../../utils/format";

function Box({ title, note, rows, tone }) {
  return (
    <section className={`rounded-lg p-5 shadow-sm ${tone}`}>
      <h2 className="font-bold">{title}</h2>
      <p className="mb-3 text-xs text-gray-500">{note}</p>
      <p className="text-3xl font-bold">{formatPrice(rows.earnings)}</p>
      <dl className="mt-3 space-y-1 text-sm">
        <div className="flex justify-between"><dt>Orders</dt><dd>{rows.orders}</dd></div>
        <div className="flex justify-between"><dt>Total sales</dt><dd>{formatPrice(rows.sales)}</dd></div>
        <div className="flex justify-between"><dt>ShopKart commission</dt><dd>&minus; {formatPrice(rows.commission)}</dd></div>
      </dl>
    </section>
  );
}

export default function Earnings() {
  const [data, setData] = useState(null);
  const [payouts, setPayouts] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/seller/payouts/").then((res) => setPayouts(res.data.payouts)).catch(() => {});
    api
      .get("/seller/earnings/")
      .then((res) => setData(res.data))
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  return (
    <div className="mx-auto max-w-4xl space-y-4 px-4 py-6">
      <h1 className="text-2xl font-bold">Earnings</h1>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}
      {data && (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <Box title="Earned" note="Orders that were delivered, after commission." rows={data.earned} tone="bg-green-50 ring-1 ring-green-200" />
            <Box title="Pending" note="Orders still on their way. You earn this once they are delivered." rows={data.pending} tone="bg-white" />
          </div>
          <section className="rounded-lg bg-white p-5 shadow-sm">
            <h2 className="font-bold">Payouts</h2>
            <p className="text-xs text-gray-500">Earned and not yet paid to your bank account:</p>
            <p className="text-3xl font-bold">{formatPrice(data.balance)}</p>
            <p className="mt-1 text-sm text-gray-600">Already paid to you: {formatPrice(data.paid)}</p>
            {payouts && payouts.length > 0 && (
              <ul className="mt-3 space-y-1 border-t pt-3 text-sm">
                {payouts.map((p) => (
                  <li key={p.id}>{formatDate(p.created_at)} - {formatPrice(p.amount)} · ref {p.reference}</li>
                ))}
              </ul>
            )}
          </section>
          <p className="text-sm text-gray-600">Cancelled orders: {data.cancelled.orders} (not counted anywhere above).</p>
          <p className="rounded bg-yellow-50 px-3 py-2 text-sm text-yellow-800">
            Payouts are sent to your bank account by ShopKart for delivered orders. Check that your <Link to="/seller/store" className="font-semibold underline">bank details</Link> are filled in.
          </p>
        </>
      )}
    </div>
  );
}
