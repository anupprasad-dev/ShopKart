import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api/client";
import ReviewsSection from "../components/ReviewsSection";
import { Stars } from "../components/Stars";
import WishlistButton from "../components/WishlistButton";
import { useShop } from "../context/ShopContext";
import { getErrorMessage } from "../utils/errors";
import { formatPrice } from "../utils/format";

export default function ProductDetail() {
  const { slug } = useParams();
  const [product, setProduct] = useState(null);
  const [selected, setSelected] = useState(0);
  const [notFound, setNotFound] = useState(false);
  const { canShop, addToCart } = useShop();
  const [qty, setQty] = useState(1);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });

  // keeps the rating shown near the title in step with the reviews below it
  const onSummary = useCallback(
    (s) => setProduct((prev) => (prev ? { ...prev, rating_average: s.average, rating_count: s.count } : prev)),
    []
  );

  const onAdd = async () => {
    setBusy(true);
    setMessage({ type: "", text: "" });
    try {
      const result = await addToCart(product.id, qty);
      if (result) setMessage({ type: "ok", text: "Added to your cart." });
    } catch (err) {
      setMessage({ type: "error", text: getErrorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let active = true;
    setProduct(null);
    setSelected(0);
    setQty(1);
    setMessage({ type: "", text: "" });
    setNotFound(false);
    api
      .get(`/products/${slug}/`)
      .then((res) => active && setProduct(res.data))
      .catch(() => active && setNotFound(true));
    return () => {
      active = false;
    };
  }, [slug]);

  if (notFound) {
    return (
      <div className="mt-20 text-center">
        <p className="mb-3 text-gray-600">This product is not available.</p>
        <Link to="/" className="font-medium text-brand">Back to shopping</Link>
      </div>
    );
  }
  if (!product) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  const image = product.images[selected];

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <Link to="/" className="text-sm text-brand">&larr; Back to products</Link>
      <div className="mt-4 grid gap-8 rounded-lg bg-white p-6 shadow-sm md:grid-cols-2">
        {/* Gallery */}
        <div>
          <div className="aspect-square overflow-hidden rounded bg-gray-100">
            {image ? (
              <img src={image.url} alt={image.alt || product.name} className="h-full w-full object-contain" />
            ) : (
              <div className="flex h-full items-center justify-center text-gray-400">No image</div>
            )}
          </div>
          {product.images.length > 1 && (
            <div className="mt-3 flex gap-2 overflow-x-auto">
              {product.images.map((img, i) => (
                <button
                  key={img.id}
                  onClick={() => setSelected(i)}
                  className={`h-16 w-16 shrink-0 overflow-hidden rounded border-2 ${i === selected ? "border-brand" : "border-transparent"}`}
                >
                  <img src={img.thumb} alt="" className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Info */}
        <div>
          <p className="text-sm text-gray-500">
            {product.category.name}
            {product.brand && ` · ${product.brand}`}
          </p>
          <h1 className="mt-1 text-2xl font-bold">{product.name}</h1>
          {product.rating_count > 0 && (
            <a href="#reviews" className="mt-1 flex items-center gap-2 text-sm">
              <Stars value={product.rating_average} />
              <span className="font-semibold">{Number(product.rating_average).toFixed(1)}</span>
              <span className="text-gray-500">({product.rating_count} review{product.rating_count > 1 ? "s" : ""})</span>
            </a>
          )}
          {product.store && (
            <p className="mt-1 text-sm text-gray-600">
              Sold by{" "}
              <Link to={`/store/${product.store.slug}`} className="font-medium text-brand">
                {product.store.name}
              </Link>
            </p>
          )}
          <div className="mt-4 flex flex-wrap items-baseline gap-3">
            <span className="text-3xl font-bold">{formatPrice(product.price)}</span>
            {product.discount_percent > 0 && (
              <>
                <span className="text-gray-400 line-through">{formatPrice(product.mrp)}</span>
                <span className="font-semibold text-green-600">{product.discount_percent}% off</span>
              </>
            )}
          </div>
          <p className={`mt-3 text-sm font-medium ${product.in_stock ? "text-green-700" : "text-red-600"}`}>
            {!product.in_stock
              ? "Out of stock"
              : product.stock <= 5
              ? `Only ${product.stock} left`
              : "In stock"}
          </p>
          <p className="mt-2 text-sm text-gray-600">Cash on Delivery available</p>

          {canShop && product.in_stock && (
            <div className="mt-5 flex flex-wrap items-center gap-3">
              <label className="text-sm">
                Qty{" "}
                <select
                  value={qty}
                  onChange={(e) => setQty(Number(e.target.value))}
                  className="ml-1 rounded border bg-white px-2 py-2"
                >
                  {Array.from({ length: Math.min(product.stock, 10) }, (_, i) => i + 1).map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </label>
              <button
                onClick={onAdd}
                disabled={busy}
                className="rounded bg-accent px-8 py-2.5 font-semibold text-white disabled:opacity-60"
              >
                {busy ? "Adding..." : "Add to cart"}
              </button>
              <WishlistButton productId={product.id} className="border" />
            </div>
          )}
          {canShop && !product.in_stock && (
            <div className="mt-5">
              <WishlistButton productId={product.id} className="border" />
            </div>
          )}
          {message.text && (
            <p className={`mt-3 text-sm ${message.type === "ok" ? "text-green-700" : "text-red-600"}`}>
              {message.text}{" "}
              {message.type === "ok" && <Link to="/cart" className="font-semibold underline">View cart</Link>}
            </p>
          )}

          <h2 className="mt-6 font-semibold">Description</h2>
          <p className="mt-1 whitespace-pre-line text-sm text-gray-700">{product.description}</p>
        </div>
      </div>
      <ReviewsSection slug={product.slug} onSummary={onSummary} />
    </div>
  );
}
