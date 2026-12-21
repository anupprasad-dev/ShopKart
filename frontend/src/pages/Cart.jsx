import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useShop } from "../context/ShopContext";
import { getErrorMessage } from "../utils/errors";
import { formatPrice } from "../utils/format";

export default function Cart() {
  const { cart, refreshCart, setQuantity, removeItem } = useShop();
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  // Always load a fresh cart when the page opens, so prices and stock are current
  useEffect(() => {
    refreshCart()
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoaded(true));
  }, [refreshCart]);

  const run = async (id, action) => {
    setError("");
    setBusyId(id);
    try {
      await action();
    } catch (err) {
      setError(getErrorMessage(err));
      refreshCart().catch(() => {});
    } finally {
      setBusyId(null);
    }
  };

  if (!loaded && !cart) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  if (!cart || cart.items.length === 0) {
    return (
      <div className="mx-auto mt-20 max-w-md rounded-lg bg-white p-10 text-center shadow-sm">
        <h1 className="mb-2 text-xl font-bold">Your cart is empty</h1>
        <p className="mb-5 text-sm text-gray-500">Add products you like and they will show up here.</p>
        <Link to="/" className="rounded bg-accent px-6 py-2 font-semibold text-white">Start shopping</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-6 lg:grid-cols-[1fr_320px]">
      <section>
        <h1 className="mb-4 text-2xl font-bold">My Cart ({cart.item_count})</h1>
        {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        {cart.unavailable_count > 0 && (
          <p className="mb-3 rounded bg-yellow-50 px-3 py-2 text-sm text-yellow-800">
            Some items cannot be bought right now. They are not included in the total.
          </p>
        )}

        <ul className="space-y-3">
          {cart.items.map((item) => {
            const p = item.product;
            const maxQty = Math.min(p.stock, 10);
            return (
              <li key={item.id} className={`flex gap-4 rounded-lg bg-white p-4 shadow-sm ${item.available ? "" : "opacity-80"}`}>
                <Link to={`/products/${p.slug}`} className="h-24 w-24 shrink-0 overflow-hidden rounded bg-gray-100">
                  {p.image && <img src={p.image} alt="" className="h-full w-full object-cover" />}
                </Link>
                <div className="min-w-0 flex-1">
                  <Link to={`/products/${p.slug}`} className="line-clamp-2 font-medium hover:text-brand">{p.name}</Link>
                  {p.store && <p className="text-xs text-gray-500">Sold by {p.store.name}</p>}
                  <div className="mt-1 flex flex-wrap items-baseline gap-2">
                    <span className="font-semibold">{formatPrice(p.price)}</span>
                    {Number(p.mrp) > Number(p.price) && (
                      <span className="text-xs text-gray-400 line-through">{formatPrice(p.mrp)}</span>
                    )}
                  </div>
                  {item.issue && <p className="mt-1 text-sm font-medium text-red-600">{item.issue}</p>}

                  <div className="mt-2 flex flex-wrap items-center gap-4">
                    <div className="flex items-center rounded border">
                      <button
                        aria-label="Decrease quantity"
                        disabled={busyId === item.id || item.quantity <= 1}
                        onClick={() => run(item.id, () => setQuantity(item.id, item.quantity - 1))}
                        className="px-3 py-1 disabled:opacity-40"
                      >
                        &minus;
                      </button>
                      <span className="min-w-8 text-center text-sm">{item.quantity}</span>
                      <button
                        aria-label="Increase quantity"
                        disabled={busyId === item.id || item.quantity >= maxQty}
                        onClick={() => run(item.id, () => setQuantity(item.id, item.quantity + 1))}
                        className="px-3 py-1 disabled:opacity-40"
                      >
                        +
                      </button>
                    </div>
                    <button
                      disabled={busyId === item.id}
                      onClick={() => run(item.id, () => removeItem(item.id))}
                      className="text-sm font-medium text-red-600"
                    >
                      Remove
                    </button>
                  </div>
                </div>
                <p className="shrink-0 font-semibold">{formatPrice(item.line_total)}</p>
              </li>
            );
          })}
        </ul>
      </section>

      <aside className="h-fit space-y-3 rounded-lg bg-white p-5 shadow-sm">
        <h2 className="font-bold">Price details</h2>
        <dl className="space-y-2 text-sm">
          <div className="flex justify-between"><dt>Price (MRP)</dt><dd>{formatPrice(cart.total_mrp)}</dd></div>
          <div className="flex justify-between text-green-700"><dt>Discount</dt><dd>&minus; {formatPrice(cart.discount)}</dd></div>
          <div className="flex justify-between"><dt>Items total</dt><dd>{formatPrice(cart.subtotal)}</dd></div>
          <div className="flex justify-between">
            <dt>Delivery</dt>
            <dd>{Number(cart.delivery_charge) === 0 ? <span className="text-green-700">FREE</span> : formatPrice(cart.delivery_charge)}</dd>
          </div>
          <div className="flex justify-between border-t pt-2 text-base font-bold"><dt>Total</dt><dd>{formatPrice(cart.total)}</dd></div>
        </dl>
        {Number(cart.delivery_charge) > 0 && (
          <p className="text-xs text-gray-500">Add {formatPrice(cart.free_delivery_above - cart.subtotal)} more for free delivery.</p>
        )}
        <p className="text-xs text-gray-500">Payment: Cash on Delivery.</p>
        {cart.subtotal > 0 ? (
          <Link to="/checkout" className="block w-full rounded bg-accent py-2.5 text-center font-semibold text-white">
            Proceed to checkout
          </Link>
        ) : (
          <button disabled className="w-full cursor-not-allowed rounded bg-gray-300 py-2.5 font-semibold text-gray-600">
            Nothing to check out
          </button>
        )}
      </aside>
    </div>
  );
}
