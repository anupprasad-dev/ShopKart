import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api/client";
import { formatPrice } from "../utils/format";

export default function ProductDetail() {
  const { slug } = useParams();
  const [product, setProduct] = useState(null);
  const [selected, setSelected] = useState(0);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    let active = true;
    setProduct(null);
    setSelected(0);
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

          <h2 className="mt-6 font-semibold">Description</h2>
          <p className="mt-1 whitespace-pre-line text-sm text-gray-700">{product.description}</p>
        </div>
      </div>
    </div>
  );
}
