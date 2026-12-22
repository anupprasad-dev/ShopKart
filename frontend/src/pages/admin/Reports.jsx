import { useEffect, useState } from "react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";
import { formatPrice } from "../../utils/format";

const PERIODS = [7, 30, 90];

function Card({ label, value, note }) {
  return (
    <div className="rounded-lg bg-white p-4 shadow-sm">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
      {note && <p className="text-xs text-gray-400">{note}</p>}
    </div>
  );
}

export default function Reports() {
  const { user } = useAuth();
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setData(null);
    api
      .get(`/admin/reports/?days=${days}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [days]);

  // The CSV needs the login token, so it is fetched with the API client and then saved as a file
  const download = async () => {
    try {
      const res = await api.get(`/admin/reports/export/?days=${days}`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `shopkart-delivered-last-${days}-days.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const max = data ? Math.max(1, ...data.daily.map((d) => Number(d.sales))) : 1;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Reports</h1>
        <div className="flex items-center gap-2">
          {PERIODS.map((p) => (
            <button key={p} onClick={() => setDays(p)} className={`rounded-full border px-3 py-1 text-sm ${days === p ? "bg-slate-900 text-white" : "bg-white"}`}>
              Last {p} days
            </button>
          ))}
          {user.role === "admin" && (
            <button onClick={download} className="rounded border bg-white px-3 py-1 text-sm font-medium">Download CSV</button>
          )}
        </div>
      </div>
      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!data && !error && <p className="text-gray-500">Loading...</p>}

      {data && (
        <>
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <Card label="Packages placed" value={data.totals.placed} />
            <Card label="Delivered" value={data.totals.delivered} />
            <Card label="Cancelled" value={data.totals.cancelled} />
            <Card label="Sales (delivered)" value={formatPrice(data.totals.sales)} />
            <Card label="ShopKart commission" value={formatPrice(data.totals.commission)} />
          </section>

          <section className="rounded-lg bg-white p-5 shadow-sm">
            <h2 className="mb-3 font-semibold">Delivered sales per day</h2>
            <div className="flex h-40 items-end gap-px" role="img" aria-label="Bar chart of delivered sales per day">
              {data.daily.map((d) => (
                <div key={d.date} className="group relative flex h-full flex-1 items-end">
                  <div
                    className="w-full rounded-t bg-brand/80 group-hover:bg-brand"
                    style={{ height: `${(Number(d.sales) / max) * 100}%`, minHeight: Number(d.sales) > 0 ? 2 : 0 }}
                  />
                  <span className="pointer-events-none absolute -top-1 left-1/2 hidden -translate-x-1/2 -translate-y-full whitespace-nowrap rounded bg-slate-900 px-2 py-1 text-xs text-white group-hover:block">
                    {d.date}: {formatPrice(d.sales)} ({d.delivered} delivered)
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-1 flex justify-between text-xs text-gray-500"><span>{data.from}</span><span>{data.to}</span></div>
          </section>

          <div className="grid gap-4 md:grid-cols-2">
            <section className="rounded-lg bg-white p-5 shadow-sm">
              <h2 className="mb-2 font-semibold">Top sellers</h2>
              {data.top_sellers.length === 0 ? <p className="text-sm text-gray-500">No deliveries in this period.</p> : (
                <table className="w-full text-sm">
                  <thead className="text-left text-gray-500"><tr><th>Store</th><th className="text-right">Parcels</th><th className="text-right">Sales</th></tr></thead>
                  <tbody>
                    {data.top_sellers.map((s) => (
                      <tr key={s.id} className="border-t"><td className="py-1">{s.name}</td><td className="text-right">{s.parcels}</td><td className="text-right">{formatPrice(s.sales)}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
            <section className="rounded-lg bg-white p-5 shadow-sm">
              <h2 className="mb-2 font-semibold">Top products</h2>
              {data.top_products.length === 0 ? <p className="text-sm text-gray-500">No deliveries in this period.</p> : (
                <table className="w-full text-sm">
                  <thead className="text-left text-gray-500"><tr><th>Product</th><th className="text-right">Units</th><th className="text-right">Revenue</th></tr></thead>
                  <tbody>
                    {data.top_products.map((p) => (
                      <tr key={p.product_name} className="border-t"><td className="py-1">{p.product_name}</td><td className="text-right">{p.units}</td><td className="text-right">{formatPrice(p.revenue)}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>

          <section className="grid gap-4 sm:grid-cols-2">
            <Card label="Cash still with delivery partners" value={formatPrice(data.owed.cash_with_partners)} note="Collected on delivery, not yet handed over (all time)" />
            <Card label="Still to pay to sellers" value={formatPrice(data.owed.payable_to_sellers)} note="Delivered orders, after commission, not yet paid out (all time)" />
          </section>
        </>
      )}
    </div>
  );
}
