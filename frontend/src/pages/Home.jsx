import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../api/client";
import Pagination from "../components/Pagination";
import ProductCard from "../components/ProductCard";
import { buildCategoryTree } from "../utils/format";
import { getErrorMessage } from "../utils/errors";

const PAGE_SIZE = 20;

export default function Home() {
  const [params, setParams] = useSearchParams();
  const [categories, setCategories] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [price, setPrice] = useState({
    min: params.get("min_price") || "",
    max: params.get("max_price") || "",
  });

  const paramString = params.toString();
  const tree = useMemo(() => buildCategoryTree(categories), [categories]);
  const activeCategory = params.get("category") || "";
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    api.get("/categories/").then((res) => setCategories(res.data)).catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api
      .get(`/products/?${paramString}`)
      .then((res) => active && setData(res.data))
      .catch((err) => active && setError(getErrorMessage(err)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [paramString]);

  // Changes one or more filters. Any filter change goes back to page 1.
  const update = (changes) => {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([key, value]) => {
      if (value === "" || value == null) next.delete(key);
      else next.set(key, value);
    });
    if (!("page" in changes)) next.delete("page");
    setParams(next);
  };

  const applyPrice = (e) => {
    e.preventDefault();
    update({ min_price: price.min, max_price: price.max });
  };

  const clearAll = () => {
    setPrice({ min: "", max: "" });
    setParams(new URLSearchParams());
  };

  const search = params.get("search");

  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-6 md:grid-cols-[220px_1fr]">
      {/* Filters */}
      <aside className="space-y-6 text-sm">
        <section>
          <h2 className="mb-2 font-semibold">Categories</h2>
          <ul className="space-y-1">
            <li>
              <button
                onClick={() => update({ category: "" })}
                className={!activeCategory ? "font-semibold text-brand" : "hover:text-brand"}
              >
                All products
              </button>
            </li>
            {tree.map((root) => (
              <li key={root.id}>
                <button
                  onClick={() => update({ category: root.slug })}
                  className={activeCategory === root.slug ? "font-semibold text-brand" : "hover:text-brand"}
                >
                  {root.name}
                </button>
                {(activeCategory === root.slug || root.children.some((c) => c.slug === activeCategory)) && (
                  <ul className="ml-3 mt-1 space-y-1 border-l pl-3">
                    {root.children.map((child) => (
                      <li key={child.id}>
                        <button
                          onClick={() => update({ category: child.slug })}
                          className={activeCategory === child.slug ? "font-semibold text-brand" : "text-gray-600 hover:text-brand"}
                        >
                          {child.name}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </section>

        <form onSubmit={applyPrice}>
          <h2 className="mb-2 font-semibold">Price (₹)</h2>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min="0"
              placeholder="Min"
              value={price.min}
              onChange={(e) => setPrice({ ...price, min: e.target.value })}
              className="w-full rounded border px-2 py-1"
            />
            <span>to</span>
            <input
              type="number"
              min="0"
              placeholder="Max"
              value={price.max}
              onChange={(e) => setPrice({ ...price, max: e.target.value })}
              className="w-full rounded border px-2 py-1"
            />
          </div>
          <button className="mt-2 w-full rounded bg-brand py-1.5 font-medium text-white">Apply</button>
        </form>

        {paramString && (
          <button onClick={clearAll} className="text-brand underline">
            Clear all filters
          </button>
        )}
      </aside>

      {/* Results */}
      <section>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-gray-600">
            {search ? `Results for "${search}"` : "Latest products"}
            {data && <span> · {data.count} found</span>}
          </p>
          <label className="text-sm">
            Sort by{" "}
            <select
              value={params.get("ordering") || ""}
              onChange={(e) => update({ ordering: e.target.value })}
              className="rounded border bg-white px-2 py-1"
            >
              <option value="">Newest first</option>
              <option value="price">Price: low to high</option>
              <option value="-price">Price: high to low</option>
              <option value="-rating_average">Top rated</option>
            </select>
          </label>
        </div>

        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        {loading && <p className="py-10 text-center text-gray-500">Loading...</p>}

        {!loading && data && data.results.length === 0 && (
          <div className="rounded-lg bg-white py-16 text-center text-gray-500 shadow-sm">
            No products found. Try changing your filters.
          </div>
        )}

        {!loading && data && data.results.length > 0 && (
          <>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {data.results.map((p) => (
                <ProductCard key={p.id} product={p} />
              ))}
            </div>
            <Pagination
              page={page}
              count={data.count}
              pageSize={PAGE_SIZE}
              onChange={(p) => {
                update({ page: p });
                window.scrollTo({ top: 0 });
              }}
            />
          </>
        )}
      </section>
    </div>
  );
}
