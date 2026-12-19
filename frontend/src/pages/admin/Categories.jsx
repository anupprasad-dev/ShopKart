import { useCallback, useEffect, useMemo, useState } from "react";
import api from "../../api/client";
import FormField from "../../components/FormField";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";

const EMPTY = { id: null, name: "", parent: "", is_active: true, image: null };

export default function Categories() {
  const { user } = useAuth();
  const isAdmin = user.role === "admin";
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [fileKey, setFileKey] = useState(0); // used to clear the file input

  const load = useCallback(
    () =>
      api
        .get("/admin/categories/")
        .then((res) => setCategories(res.data))
        .catch((err) => setError(getErrorMessage(err))),
    []
  );

  useEffect(() => {
    load();
  }, [load]);

  const roots = useMemo(() => categories.filter((c) => c.parent === null), [categories]);
  const rows = useMemo(
    () => roots.flatMap((root) => [root, ...categories.filter((c) => c.parent === root.id)]),
    [roots, categories]
  );
  const editing = form.id ? categories.find((c) => c.id === form.id) : null;
  const hasChildren = editing ? categories.some((c) => c.parent === editing.id) : false;
  const nameOf = (id) => categories.find((c) => c.id === id)?.name;

  const reset = () => {
    setForm(EMPTY);
    setFileKey((k) => k + 1);
  };

  const startEdit = (c) => {
    setError("");
    setNotice("");
    setForm({ id: c.id, name: c.name, parent: c.parent ? String(c.parent) : "", is_active: c.is_active, image: null });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    const body = new FormData();
    body.append("name", form.name);
    body.append("parent", form.parent); // empty string means "no parent"
    body.append("is_active", form.is_active ? "true" : "false");
    if (form.image) body.append("image", form.image);
    try {
      if (form.id) await api.patch(`/admin/categories/${form.id}/`, body);
      else await api.post("/admin/categories/", body);
      setNotice(form.id ? "Category updated." : "Category created.");
      reset();
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const toggleActive = async (c) => {
    try {
      await api.patch(`/admin/categories/${c.id}/`, { is_active: !c.is_active });
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const remove = async (c) => {
    if (!window.confirm(`Delete the category "${c.name}"? This cannot be undone.`)) return;
    try {
      await api.delete(`/admin/categories/${c.id}/`);
      setNotice("Category deleted.");
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold">Categories</h1>

      <form onSubmit={onSubmit} className="grid gap-4 rounded-lg bg-white p-5 shadow-sm sm:grid-cols-2">
        <h2 className="font-semibold sm:col-span-2">{form.id ? `Edit "${editing?.name}"` : "Add a category"}</h2>
        <FormField label="Name" required maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-700">Parent category</span>
          <select
            value={form.parent}
            disabled={hasChildren}
            onChange={(e) => setForm({ ...form, parent: e.target.value })}
            className="w-full rounded border border-gray-300 px-3 py-2 disabled:bg-gray-100"
          >
            <option value="">None (main category)</option>
            {roots
              .filter((r) => r.id !== form.id)
              .map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
          </select>
          {hasChildren && <span className="mt-1 block text-xs text-gray-500">This category has sub categories, so it must stay a main category.</span>}
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-700">Image (optional)</span>
          <input
            key={fileKey}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => setForm({ ...form, image: e.target.files[0] || null })}
            className="w-full text-sm"
          />
        </label>
        <label className="flex items-center gap-2 self-end pb-2 text-sm">
          <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
          Visible in the store
        </label>

        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700 sm:col-span-2">{error}</p>}
        {notice && <p className="rounded bg-green-50 px-3 py-2 text-sm text-green-700 sm:col-span-2">{notice}</p>}
        <div className="flex gap-3 sm:col-span-2">
          <button disabled={busy} className="rounded bg-accent px-5 py-2 font-semibold text-white disabled:opacity-60">
            {busy ? "Saving..." : form.id ? "Save changes" : "Add category"}
          </button>
          {form.id && (
            <button type="button" onClick={reset} className="rounded border px-5 py-2">
              Cancel
            </button>
          )}
        </div>
      </form>

      <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b bg-gray-50 text-gray-600">
            <tr>
              <th className="p-3">Category</th>
              <th className="p-3">Products</th>
              <th className="p-3">Store visibility</th>
              <th className="p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={4} className="p-8 text-center text-gray-500">
                  No categories yet. Add your first one above.
                </td>
              </tr>
            )}
            {rows.map((c) => (
              <tr key={c.id} className="border-b last:border-0">
                <td className="p-3">
                  <div className={`flex items-center gap-3 ${c.parent ? "pl-6" : ""}`}>
                    <div className="h-10 w-10 shrink-0 overflow-hidden rounded bg-gray-100">
                      {c.image_url && <img src={c.image_url} alt="" className="h-full w-full object-cover" />}
                    </div>
                    <div>
                      <p className={c.parent ? "" : "font-semibold"}>{c.name}</p>
                      {c.parent && <p className="text-xs text-gray-500">in {nameOf(c.parent)}</p>}
                    </div>
                  </div>
                </td>
                <td className="p-3">{c.product_count}</td>
                <td className="p-3">
                  <button
                    onClick={() => toggleActive(c)}
                    className={`rounded px-2 py-1 text-xs font-medium ${c.is_active ? "bg-green-100 text-green-700" : "bg-gray-200 text-gray-600"}`}
                  >
                    {c.is_active ? "Visible" : "Hidden"}
                  </button>
                </td>
                <td className="p-3">
                  <div className="flex gap-3">
                    <button onClick={() => startEdit(c)} className="font-medium text-brand">Edit</button>
                    {isAdmin && (
                      <button onClick={() => remove(c)} className="font-medium text-red-600">Delete</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {isAdmin && (
        <p className="text-xs text-gray-500">
          A category that has products or sub categories cannot be deleted. Hide it instead.
        </p>
      )}
    </div>
  );
}
