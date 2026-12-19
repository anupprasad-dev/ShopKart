import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api/client";
import Pagination from "../components/Pagination";
import ProductCard from "../components/ProductCard";

export default function StorePage() {
  const { slug } = useParams();
  const [store, setStore] = useState(null);
  const [notFound, setNotFound] = useState(false);
  const [page, setPage] = useState(1);
  const [products, setProducts] = useState(null);

  useEffect(() => {
    let active = true;
    setStore(null);
    setNotFound(false);
    setPage(1);
    api
      .get(`/stores/${slug}/`)
      .then((res) => active && setStore(res.data))
      .catch(() => active && setNotFound(true));
    return () => {
      active = false;
    };
  }, [slug]);

  useEffect(() => {
    let active = true;
    api
      .get(`/products/?store=${encodeURIComponent(slug)}&page=${page}`)
      .then((res) => active && setProducts(res.data))
      .catch(() => active && setProducts({ count: 0, results: [] }));
    return () => {
      active = false;
    };
  }, [slug, page]);

  if (notFound) {
    return (
      <div className="mt-20 text-center">
        <p className="mb-3 text-gray-600">This store is not available.</p>
        <Link to="/" className="font-medium text-brand">Back to shopping</Link>
      </div>
    );
  }
  if (!store) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6">
      <header className="flex items-center gap-4 rounded-lg bg-white p-5 shadow-sm">
        <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded bg-gray-100 text-2xl font-bold text-gray-400">
          {store.logo_url ? (
            <img src={store.logo_url} alt="" className="h-full w-full object-cover" />
          ) : (
            store.store_name[0]
          )}
        </div>
        <div>
          <h1 className="text-2xl font-bold">{store.store_name}</h1>
          <p className="text-sm text-gray-500">
            {store.city}, {store.state} · Selling on ShopKart since {new Date(store.member_since).getFullYear()} ·{" "}
            {store.product_count} products
          </p>
          {store.description && <p className="mt-2 whitespace-pre-line text-sm text-gray-700">{store.description}</p>}
        </div>
      </header>

      {products && products.results.length === 0 && (
        <div className="rounded-lg bg-white py-14 text-center text-gray-500 shadow-sm">No products yet.</div>
      )}
      {products && products.results.length > 0 && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {products.results.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
          <Pagination page={page} count={products.count} onChange={setPage} />
        </>
      )}
    </div>
  );
}
