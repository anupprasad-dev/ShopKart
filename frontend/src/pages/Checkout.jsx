import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api/client";
import { useShop } from "../context/ShopContext";
import { getErrorMessage } from "../utils/errors";
import { formatPrice } from "../utils/format";

export default function Checkout() {
  const { cart, refreshCart } = useShop();
  const navigate = useNavigate();
  const [addresses, setAddresses] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");
  const [issues, setIssues] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([refreshCart(), api.get("/addresses/")])
      .then(([, res]) => {
        setAddresses(res.data);
        const preferred = res.data.find((a) => a.is_default) || res.data[0];
        setSelected(preferred ? preferred.id : null);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoaded(true));
  }, [refreshCart]);

  if (!loaded) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  if (!cart || cart.items.length === 0) {
    return (
      <div className="mx-auto mt-20 max-w-md rounded-lg bg-white p-10 text-center shadow-sm">
        <h1 className="mb-2 text-xl font-bold">Nothing to check out</h1>
        <p className="mb-5 text-sm text-gray-500">Your cart is empty.</p>
        <Link to="/" className="rounded bg-accent px-6 py-2 font-semibold text-white">Start shopping</Link>
      </div>
    );
  }

  const blocked = cart.unavailable_count > 0;
  const overLimit = Number(cart.total) > cart.cod_max_order_value;
  const canPlace = selected && !blocked && !overLimit && !busy;

  const placeOrder = async () => {
    setBusy(true);
    setError("");
    setIssues([]);
    try {
      const { data } = await api.post("/orders/", { address_id: selected });
      await refreshCart().catch(() => {});
      navigate(`/orders/${data.number}`, { state: { placed: true }, replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
      setIssues(err.response?.data?.issues || []);
      refreshCart().catch(() => {});
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-6 lg:grid-cols-[1fr_340px]">
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Checkout</h1>
        {error && (
          <div className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">
            <p>{error}</p>
            {issues.length > 0 && (
              <ul className="mt-1 list-disc pl-5">
                {issues.map((i, n) => <li key={n}>{i.product}: {i.message}</li>)}
              </ul>
            )}
            {issues.length > 0 && <Link to="/cart" className="mt-1 inline-block font-semibold underline">Go to cart</Link>}
          </div>
        )}

        <section className="rounded-lg bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-bold">1. Delivery address</h2>
            <Link to="/account/addresses" className="text-sm font-medium text-brand">Add or edit addresses</Link>
          </div>
          {addresses && addresses.length === 0 ? (
            <p className="text-sm text-gray-600">
              You have no saved address yet.{" "}
              <Link to="/account/addresses" className="font-semibold text-brand underline">Add one</Link>, then come back here.
            </p>
          ) : (
            <ul className="space-y-2">
              {addresses?.map((a) => (
                <li key={a.id}>
                  <label className={`flex cursor-pointer gap-3 rounded border p-3 text-sm ${selected === a.id ? "border-brand bg-blue-50" : ""}`}>
                    <input type="radio" name="address" checked={selected === a.id} onChange={() => setSelected(a.id)} className="mt-1" />
                    <span>
                      <span className="font-semibold">{a.full_name}</span>{" "}
                      <span className="text-gray-500">({a.address_type}) &middot; {a.phone}</span>
                      <br />
                      {a.line1}{a.line2 ? `, ${a.line2}` : ""}{a.landmark ? `, ${a.landmark}` : ""}
                      <br />
                      {a.city}, {a.state} - {a.pincode}
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-lg bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold">2. Payment</h2>
          <p className="rounded border border-brand bg-blue-50 p-3 text-sm">
            <span className="font-semibold">Cash on Delivery</span> - pay in cash when your order arrives.
          </p>
        </section>

        <section className="rounded-lg bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold">3. Items ({cart.item_count})</h2>
          <ul className="divide-y">
            {cart.items.map((item) => (
              <li key={item.id} className="flex items-center gap-3 py-2 text-sm">
                <div className="h-12 w-12 shrink-0 overflow-hidden rounded bg-gray-100">
                  {item.product.image && <img src={item.product.image} alt="" className="h-full w-full object-cover" />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="line-clamp-1 font-medium">{item.product.name}</p>
                  <p className="text-gray-500">Qty {item.quantity}</p>
                  {item.issue && <p className="font-medium text-red-600">{item.issue}</p>}
                </div>
                <p className="font-semibold">{formatPrice(item.line_total)}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <aside className="h-fit space-y-3 rounded-lg bg-white p-5 shadow-sm">
        <h2 className="font-bold">Order summary</h2>
        <dl className="space-y-2 text-sm">
          <div className="flex justify-between"><dt>Items total</dt><dd>{formatPrice(cart.subtotal)}</dd></div>
          <div className="flex justify-between">
            <dt>Delivery</dt>
            <dd>{Number(cart.delivery_charge) === 0 ? <span className="text-green-700">FREE</span> : formatPrice(cart.delivery_charge)}</dd>
          </div>
          <div className="flex justify-between border-t pt-2 text-base font-bold"><dt>Pay on delivery</dt><dd>{formatPrice(cart.total)}</dd></div>
        </dl>
        {Number(cart.delivery_charge) > 0 && (
          <p className="text-xs text-gray-500">Free delivery on orders of {formatPrice(cart.free_delivery_above)} or more.</p>
        )}
        {blocked && <p className="text-sm font-medium text-red-600">Some items cannot be bought. <Link to="/cart" className="underline">Fix your cart</Link>.</p>}
        {overLimit && <p className="text-sm font-medium text-red-600">Cash on delivery is available up to {formatPrice(cart.cod_max_order_value)} per order.</p>}
        <button
          onClick={placeOrder}
          disabled={!canPlace}
          className="w-full rounded bg-accent py-2.5 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Placing order..." : "Place order"}
        </button>
        <p className="text-xs text-gray-500">By placing the order you agree to pay the amount above in cash on delivery.</p>
      </aside>
    </div>
  );
}
