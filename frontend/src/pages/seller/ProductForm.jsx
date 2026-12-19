import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../api/client";
import FormField from "../../components/FormField";
import StatusBadge from "../../components/StatusBadge";
import { getErrorMessage } from "../../utils/errors";
import { buildCategoryTree } from "../../utils/format";

const MAX_IMAGES = 6;
const MAX_MB = 5;
const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"];

const EMPTY = { name: "", brand: "", category: "", price: "", mrp: "", stock: "0", description: "", is_active: true };

export default function ProductForm() {
  const { id } = useParams(); // present when editing
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY);
  const [product, setProduct] = useState(null);
  const [tree, setTree] = useState([]);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState(false);
  const [images, setImages] = useState([]);
  const [imageError, setImageError] = useState("");
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    api.get("/categories/").then((res) => setTree(buildCategoryTree(res.data))).catch(() => {});
  }, []);

  const loadProduct = () =>
    api.get(`/seller/products/${id}/`).then((res) => {
      const p = res.data;
      setProduct(p);
      setImages(p.images);
      setForm({
        name: p.name,
        brand: p.brand,
        category: String(p.category),
        price: p.price,
        mrp: p.mrp,
        stock: String(p.stock),
        description: p.description,
        is_active: p.is_active,
      });
    });

  useEffect(() => {
    if (id) loadProduct().catch((err) => setError(getErrorMessage(err)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSaved("");
    setBusy(true);
    const payload = { ...form, category: Number(form.category), stock: Number(form.stock) };
    try {
      if (id) {
        const { data } = await api.patch(`/seller/products/${id}/`, payload);
        setProduct(data);
        setSaved(
          data.status === "pending"
            ? "Saved. Your product will be reviewed by our team before it goes live."
            : "Saved."
        );
      } else {
        const { data } = await api.post("/seller/products/", payload);
        navigate(`/seller/products/${data.id}/edit`, { replace: true });
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const uploadFiles = async (fileList) => {
    setImageError("");
    setUploading(true);
    let count = images.length;
    for (const file of Array.from(fileList)) {
      if (count >= MAX_IMAGES) {
        setImageError(`A product can have at most ${MAX_IMAGES} images.`);
        break;
      }
      if (!ALLOWED_TYPES.includes(file.type)) {
        setImageError(`${file.name}: only JPEG, PNG or WEBP images are allowed.`);
        continue;
      }
      if (file.size > MAX_MB * 1024 * 1024) {
        setImageError(`${file.name}: image must be smaller than ${MAX_MB} MB.`);
        continue;
      }
      const body = new FormData();
      body.append("image", file);
      try {
        const { data } = await api.post(`/seller/products/${id}/images/`, body, { timeout: 60000 });
        setImages((prev) => [...prev, data]);
        count += 1;
      } catch (err) {
        setImageError(getErrorMessage(err));
      }
    }
    setUploading(false);
  };

  const makePrimary = async (imageId) => {
    try {
      await api.patch(`/seller/products/${id}/images/${imageId}/`, { is_primary: true });
      await loadProduct();
    } catch (err) {
      setImageError(getErrorMessage(err));
    }
  };

  const removeImage = async (imageId) => {
    if (!window.confirm("Delete this image?")) return;
    try {
      await api.delete(`/seller/products/${id}/images/${imageId}/`);
      await loadProduct();
    } catch (err) {
      setImageError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
      <div>
        <Link to="/seller/products" className="text-sm text-brand">&larr; My products</Link>
        <div className="mt-2 flex items-center gap-3">
          <h1 className="text-2xl font-bold">{id ? "Edit product" : "Add a new product"}</h1>
          {product && <StatusBadge status={product.status} />}
        </div>
        {product?.status === "rejected" && product.rejection_reason && (
          <p className="mt-2 rounded bg-red-50 px-3 py-2 text-sm text-red-700">
            Rejected: {product.rejection_reason}. Edit the product to send it for review again.
          </p>
        )}
      </div>

      <form onSubmit={onSubmit} className="space-y-4 rounded-lg bg-white p-6 shadow-sm">
        <FormField label="Product name" required maxLength={200} value={form.name} onChange={set("name")} />
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="mb-1 block font-medium text-gray-700">Category</span>
            <select
              required
              value={form.category}
              onChange={set("category")}
              className="w-full rounded border border-gray-300 px-3 py-2"
            >
              <option value="">Select a category</option>
              {tree.map((root) => (
                <optgroup key={root.id} label={root.name}>
                  {root.children.length === 0 && <option value={root.id}>{root.name}</option>}
                  {root.children.map((child) => (
                    <option key={child.id} value={child.id}>{child.name}</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
          <FormField label="Brand" maxLength={100} value={form.brand} onChange={set("brand")} />
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <FormField label="MRP (₹)" type="number" min="0.01" step="0.01" required value={form.mrp} onChange={set("mrp")} />
          <FormField label="Selling price (₹)" type="number" min="0.01" step="0.01" required value={form.price} onChange={set("price")} />
          <FormField label="Stock" type="number" min="0" step="1" required value={form.stock} onChange={set("stock")} />
        </div>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-700">Description</span>
          <textarea
            required
            rows={5}
            value={form.description}
            onChange={set("description")}
            className="w-full rounded border border-gray-300 px-3 py-2 outline-none focus:border-brand focus:ring-1 focus:ring-brand"
          />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={form.is_active}
            onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
          />
          Visible to customers (once approved)
        </label>

        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        {saved && <p className="rounded bg-green-50 px-3 py-2 text-sm text-green-700">{saved}</p>}
        <button disabled={busy} className="rounded bg-accent px-6 py-2 font-semibold text-white disabled:opacity-60">
          {busy ? "Saving..." : id ? "Save changes" : "Save and add images"}
        </button>
      </form>

      {id && (
        <section className="rounded-lg bg-white p-6 shadow-sm">
          <h2 className="mb-1 text-lg font-bold">Images</h2>
          <p className="mb-4 text-sm text-gray-500">
            Up to {MAX_IMAGES} images (JPEG, PNG or WEBP, max {MAX_MB} MB each). The first image is the main image.
            A product needs at least one image to be approved.
          </p>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {images.map((img) => (
              <div key={img.id} className="overflow-hidden rounded border">
                <img src={img.thumb} alt={img.alt || ""} className="aspect-square w-full object-cover" />
                <div className="flex items-center justify-between gap-1 p-2 text-xs">
                  {img.is_primary ? (
                    <span className="font-semibold text-green-700">Main image</span>
                  ) : (
                    <button type="button" onClick={() => makePrimary(img.id)} className="text-brand">
                      Make main
                    </button>
                  )}
                  <button type="button" onClick={() => removeImage(img.id)} className="text-red-600">
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>

          {images.length < MAX_IMAGES && (
            <label className="mt-4 inline-block cursor-pointer rounded border border-dashed border-brand px-4 py-2 text-sm font-medium text-brand">
              {uploading ? "Uploading..." : "+ Upload images"}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                disabled={uploading}
                className="hidden"
                onChange={(e) => {
                  uploadFiles(e.target.files);
                  e.target.value = "";
                }}
              />
            </label>
          )}
          {imageError && <p className="mt-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{imageError}</p>}
        </section>
      )}
    </div>
  );
}
