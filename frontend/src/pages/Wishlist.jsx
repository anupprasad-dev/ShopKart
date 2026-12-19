import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Pagination from "../components/Pagination";
import ProductCard from "../components/ProductCard";
import { useShop } from "../context/ShopContext";
import { getErrorMessage } from "../utils/errors";

export default function Wishlist() {
  const { wishIds, toggleWishlist, addToCart } = useShop();
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(() => {
    api
      .get(`/wishlist/?page=${page}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [page]);

  useEffect(load, [load]);

  // The heart on a card removes the item, so hide it from this list right away
  const visible = data?.results.filter((p) => wishIds.has(p.id)) ?? [];

  const moveToCart = async (product) => {
    setError("");
    setNotice("");
    try {
      await addToCart(product.id, 1);
      await toggleWishlist(product.id);
      setNotice(`${product.name} moved to your cart.`);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <h1 className="mb-4 text-2xl font-bold">My Wishlist</h1>
      {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {notice && (
        <p className="mb-3 rounded bg-green-50 px-3 py-2 text-sm text-green-700">
          {notice} <Link to="/cart" className="font-semibold underline">View cart</Link>
        </p>
      )}

      {data && visible.length === 0 && (
        <div className="rounded-lg bg-white py-16 text-center shadow-sm">
          <p className="mb-4 text-gray-500">Your wishlist is empty. Tap the heart on a product to save it.</p>
          <Link to="/" className="rounded bg-accent px-6 py-2 font-semibold text-white">Start shopping</Link>
        </div>
      )}

      {visible.length > 0 && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {visible.map((p) => (
              <div key={p.id} className="space-y-2">
                <ProductCard product={p} />
                {p.in_stock && (
                  <button
                    onClick={() => moveToCart(p)}
                    className="w-full rounded border border-brand py-1.5 text-sm font-medium text-brand"
                  >
                    Move to cart
                  </button>
                )}
              </div>
            ))}
          </div>
          <Pagination page={page} count={data.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
