import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import api from "../api/client";
import CancelBox from "../components/CancelBox";
import OrderItems from "../components/OrderItems";
import StatusBadge from "../components/StatusBadge";
import StatusTimeline from "../components/StatusTimeline";
import { getErrorMessage } from "../utils/errors";
import { formatPrice } from "../utils/format";

const REFRESH_MS = 15000;
const when = (v) => new Date(v).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "numeric", minute: "2-digit" });

export default function OrderDetail() {
  const { number } = useParams();
  const location = useLocation();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const justPlaced = Boolean(location.state?.placed);

  const load = useCallback(() => {
    api
      .get(`/orders/${number}/`)
      .then((res) => setOrder(res.data))
      .catch((err) =>
        setError(err.response?.status === 404 ? "We could not find this order." : getErrorMessage(err))
      );
  }, [number]);

  useEffect(load, [load]);

  // Live tracking: while the order is still moving, ask the server again every 15 seconds
  // (only when this tab is visible). It stops by itself once everything is delivered or cancelled.
  const active = order?.status === "processing";
  useEffect(() => {
    if (!active) return undefined;
    const timer = setInterval(() => {
      if (!document.hidden) load();
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, [active, load]);

  const cancel = async (shipmentNumber, reason) => {
    const { data } = await api.post(`/orders/shipments/${shipmentNumber}/cancel/`, { reason });
    setOrder(data);
  };

  if (error) {
    return (
      <div className="mx-auto mt-16 max-w-md rounded-lg bg-white p-8 text-center shadow-sm">
        <p className="mb-4 text-red-700">{error}</p>
        <Link to="/orders" className="font-semibold text-brand">Back to my orders</Link>
      </div>
    );
  }
  if (!order) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  const a = order.address;
  return (
    <div className="mx-auto max-w-4xl space-y-4 px-4 py-6">
      {justPlaced && (
        <div className="rounded-lg border border-green-300 bg-green-50 p-4 text-green-800">
          <p className="font-bold">Your order has been placed!</p>
          <p className="text-sm">Please keep {formatPrice(order.payable_amount)} ready. You pay in cash when it is delivered.</p>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold">Order {order.number}</h1>
          <p className="text-sm text-gray-500">Placed {when(order.created_at)} &middot; Cash on Delivery{active ? " · updates automatically" : ""}</p>
        </div>
        <StatusBadge status={order.status} />
      </div>

      {order.shipments.length > 1 && (
        <p className="rounded bg-blue-50 px-3 py-2 text-sm text-blue-800">
          Your items come from {order.shipments.length} different sellers, so they are packed and delivered separately.
        </p>
      )}

      {order.shipments.map((s, i) => (
        <section key={s.number} className="space-y-3 rounded-lg bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold">Package {i + 1}{s.store ? ` - sold by ` : ""}
                {s.store && <Link to={`/store/${s.store.slug}`} className="text-brand hover:underline">{s.store.name}</Link>}
              </p>
              <p className="text-xs text-gray-500">{s.number}</p>
            </div>
            <StatusBadge status={s.status} />
          </div>
          <StatusTimeline shipment={s} />
          {s.status === "out_for_delivery" && s.delivery_otp && (
            <div className="rounded-lg border-2 border-green-500 bg-green-50 p-4 text-center">
              <p className="text-sm font-medium text-green-900">Your delivery code</p>
              <p className="my-1 text-3xl font-bold tracking-[0.4em] text-green-800">{s.delivery_otp}</p>
              <p className="text-xs text-green-900">
                Tell this code to the delivery partner{s.delivery_partner ? ` (${s.delivery_partner.name}${s.delivery_partner.phone ? `, ${s.delivery_partner.phone}` : ""})` : ""} only when you
                receive the parcel, and pay {formatPrice(s.cod_amount)} in cash.
              </p>
            </div>
          )}
          <OrderItems items={s.items} linkable reviewable={s.status === "delivered"} />
          {s.events.length > 0 && (
            <details className="text-sm">
              <summary className="cursor-pointer font-medium text-brand">Tracking history</summary>
              <ul className="mt-2 space-y-1 border-l-2 pl-3">
                {[...s.events].reverse().map((e, i) => (
                  <li key={i}><span className="font-medium">{e.message}</span> <span className="text-gray-500">- {when(e.created_at)}</span></li>
                ))}
              </ul>
            </details>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
            <p className="text-sm">Package total: <span className="font-semibold">{formatPrice(s.subtotal)}</span></p>
            {s.can_cancel && <CancelBox onConfirm={(reason) => cancel(s.number, reason)} />}
          </div>
        </section>
      ))}

      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-lg bg-white p-5 text-sm shadow-sm">
          <h2 className="mb-2 font-bold">Delivery address</h2>
          <p className="font-semibold">{a.full_name}</p>
          <p>{a.line1}{a.line2 ? `, ${a.line2}` : ""}</p>
          {a.landmark && <p>Landmark: {a.landmark}</p>}
          <p>{a.city}, {a.state} - {a.pincode}</p>
          <p className="text-gray-500">Phone: {a.phone}</p>
        </section>
        <section className="rounded-lg bg-white p-5 shadow-sm">
          <h2 className="mb-2 font-bold">Payment summary</h2>
          <dl className="space-y-1 text-sm">
            <div className="flex justify-between"><dt>Items total</dt><dd>{formatPrice(order.subtotal)}</dd></div>
            <div className="flex justify-between"><dt>Delivery</dt><dd>{Number(order.delivery_charge) === 0 ? "FREE" : formatPrice(order.delivery_charge)}</dd></div>
            <div className="flex justify-between border-t pt-2 font-bold"><dt>Order total</dt><dd>{formatPrice(order.total)}</dd></div>
            {Number(order.payable_amount) !== Number(order.total) && (
              <div className="flex justify-between text-green-700"><dt>To pay after cancellations</dt><dd>{formatPrice(order.payable_amount)}</dd></div>
            )}
          </dl>
        </section>
      </div>
      <Link to="/orders" className="inline-block text-sm font-semibold text-brand">&larr; All orders</Link>
    </div>
  );
}
