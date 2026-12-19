import { useCallback, useEffect, useState } from "react";
import api from "../api/client";
import FormField from "../components/FormField";
import { INDIAN_STATES } from "../utils/constants";
import { getErrorMessage } from "../utils/errors";

const EMPTY = {
  id: null, full_name: "", phone: "", line1: "", line2: "", landmark: "",
  city: "", state: "", pincode: "", address_type: "home", is_default: false,
};
const TYPE_LABEL = { home: "Home", work: "Work", other: "Other" };

export default function Addresses() {
  const [list, setList] = useState(null);
  const [form, setForm] = useState(null); // null = form closed
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      api
        .get("/addresses/")
        .then((res) => setList(res.data))
        .catch((err) => setError(getErrorMessage(err))),
    []
  );

  useEffect(() => {
    load();
  }, [load]);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const save = async (e) => {
    e.preventDefault();
    setFormError("");
    setBusy(true);
    const { id, ...body } = form;
    try {
      if (id) await api.patch(`/addresses/${id}/`, body);
      else await api.post("/addresses/", body);
      setForm(null);
      await load();
    } catch (err) {
      setFormError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const makeDefault = async (a) => {
    setError("");
    try {
      await api.patch(`/addresses/${a.id}/`, { is_default: true });
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const remove = async (a) => {
    if (!window.confirm("Delete this address?")) return;
    setError("");
    try {
      await api.delete(`/addresses/${a.id}/`);
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const open = (address) => {
    setFormError("");
    setForm(address ? { ...EMPTY, ...address } : { ...EMPTY, is_default: list?.length === 0 });
  };

  return (
    <div className="mx-auto max-w-3xl space-y-4 px-4 py-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">My Addresses</h1>
        {!form && (
          <button onClick={() => open(null)} className="rounded bg-accent px-4 py-2 text-sm font-semibold text-white">
            + Add address
          </button>
        )}
      </div>

      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

      {form && (
        <form onSubmit={save} className="space-y-4 rounded-lg bg-white p-5 shadow-sm">
          <h2 className="font-semibold">{form.id ? "Edit address" : "New address"}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="Full name" required maxLength={100} value={form.full_name} onChange={set("full_name")} />
            <FormField label="Mobile number (10 digits)" required maxLength={10} inputMode="numeric" value={form.phone} onChange={set("phone")} />
          </div>
          <FormField label="Address line 1 (house, street)" required maxLength={200} value={form.line1} onChange={set("line1")} />
          <FormField label="Address line 2 (optional)" maxLength={200} value={form.line2} onChange={set("line2")} />
          <FormField label="Landmark (optional)" maxLength={100} value={form.landmark} onChange={set("landmark")} />
          <div className="grid gap-4 sm:grid-cols-3">
            <FormField label="City" required maxLength={80} value={form.city} onChange={set("city")} />
            <label className="block text-sm">
              <span className="mb-1 block font-medium text-gray-700">State</span>
              <select required value={form.state} onChange={set("state")} className="w-full rounded border border-gray-300 px-3 py-2">
                <option value="">Select</option>
                {INDIAN_STATES.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </label>
            <FormField label="Pincode" required maxLength={6} inputMode="numeric" value={form.pincode} onChange={set("pincode")} />
          </div>
          <div className="flex flex-wrap items-center gap-6 text-sm">
            <label className="flex items-center gap-2">
              Type
              <select value={form.address_type} onChange={set("address_type")} className="rounded border px-2 py-1.5">
                {Object.entries(TYPE_LABEL).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_default}
                disabled={Boolean(form.id) && form.is_default} // the current default can only be replaced by another address
                onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
              />
              Make this my default address
            </label>
          </div>
          {formError && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{formError}</p>}
          <div className="flex gap-3">
            <button disabled={busy} className="rounded bg-accent px-6 py-2 font-semibold text-white disabled:opacity-60">
              {busy ? "Saving..." : "Save address"}
            </button>
            <button type="button" onClick={() => setForm(null)} className="rounded border px-6 py-2">Cancel</button>
          </div>
        </form>
      )}

      {list && list.length === 0 && !form && (
        <div className="rounded-lg bg-white py-14 text-center text-gray-500 shadow-sm">
          You have no saved addresses yet.
        </div>
      )}

      <ul className="space-y-3">
        {list?.map((a) => (
          <li key={a.id} className="rounded-lg bg-white p-4 shadow-sm">
            <div className="mb-1 flex flex-wrap items-center gap-2">
              <span className="rounded bg-gray-100 px-2 py-0.5 text-xs font-medium">{TYPE_LABEL[a.address_type]}</span>
              {a.is_default && <span className="rounded bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700">Default</span>}
            </div>
            <p className="font-medium">{a.full_name} · {a.phone}</p>
            <p className="text-sm text-gray-600">
              {[a.line1, a.line2, a.landmark].filter(Boolean).join(", ")}, {a.city}, {a.state} {a.pincode}
            </p>
            <div className="mt-2 flex flex-wrap gap-4 text-sm font-medium">
              <button onClick={() => open(a)} className="text-brand">Edit</button>
              {!a.is_default && <button onClick={() => makeDefault(a)} className="text-brand">Make default</button>}
              <button onClick={() => remove(a)} className="text-red-600">Delete</button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
