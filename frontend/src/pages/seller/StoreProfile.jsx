import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../../api/client";
import FormField from "../../components/FormField";
import { getErrorMessage } from "../../utils/errors";
import { INDIAN_STATES } from "../../utils/constants";

const EMPTY = {
  store_name: "", description: "", support_phone: "",
  address_line1: "", address_line2: "", city: "", state: "", pincode: "",
  pan_number: "", gst_number: "",
  bank_account_holder: "", bank_name: "", bank_account_number: "", bank_ifsc: "",
  password: "",
};

const Section = ({ title, hint, children }) => (
  <section className="space-y-4 rounded-lg bg-white p-6 shadow-sm">
    <div>
      <h2 className="text-lg font-bold">{title}</h2>
      {hint && <p className="text-sm text-gray-500">{hint}</p>}
    </div>
    {children}
  </section>
);

export default function StoreProfile() {
  const [store, setStore] = useState(null); // null until the store has been created
  const [loaded, setLoaded] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [logo, setLogo] = useState(null);
  const [removeLogo, setRemoveLogo] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const fill = (s) =>
    setForm({
      ...EMPTY,
      store_name: s.store_name, description: s.description, support_phone: s.support_phone,
      address_line1: s.address_line1, address_line2: s.address_line2, city: s.city,
      state: s.state, pincode: s.pincode, gst_number: s.gst_number,
      bank_account_holder: s.bank_account_holder, bank_name: s.bank_name, bank_ifsc: s.bank_ifsc,
    });

  useEffect(() => {
    api
      .get("/seller/store/")
      .then((res) => {
        setStore(res.data);
        fill(res.data);
      })
      .catch((err) => {
        if (err.response?.status !== 404) setError(getErrorMessage(err));
      })
      .finally(() => setLoaded(true));
  }, []);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  // The password is only asked for when PAN or bank details are being added or changed
  const sensitiveChanged =
    form.pan_number.trim() !== "" ||
    form.bank_account_number.trim() !== "" ||
    form.bank_account_holder !== (store?.bank_account_holder || "") ||
    form.bank_ifsc.toUpperCase() !== (store?.bank_ifsc || "") ||
    form.bank_name !== (store?.bank_name || "");

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    const body = new FormData();
    Object.entries(form).forEach(([key, value]) => {
      if (key === "password" && !sensitiveChanged) return;
      body.append(key, value);
    });
    if (logo) body.append("logo", logo);
    if (removeLogo && !logo) body.append("remove_logo", "true");
    try {
      const { data } = await api.put("/seller/store/", body);
      const firstTime = !store;
      setStore(data);
      fill(data);
      setLogo(null);
      setRemoveLogo(false);
      setNotice(firstTime ? "Your store is ready. You can now add products." : "Store details saved.");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (!loaded) return <p className="py-20 text-center text-gray-500">Loading...</p>;

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-2xl font-bold">My Store</h1>
        <p className="text-sm text-gray-500">
          {store ? (
            <>
              Your public store page:{" "}
              <Link to={`/store/${store.slug}`} className="font-medium text-brand">/store/{store.slug}</Link>
            </>
          ) : (
            "Set up your store before you add products."
          )}
        </p>
      </div>

      {notice && (
        <p className="rounded bg-green-50 px-4 py-3 text-sm text-green-700">
          {notice}{" "}
          {store?.is_complete && (
            <Link to="/seller/products/new" className="font-semibold underline">Add a product</Link>
          )}
        </p>
      )}
      {store && !store.payout_ready && (
        <p className="rounded bg-yellow-50 px-4 py-3 text-sm text-yellow-800">
          Add your PAN and bank details below to receive payouts.
        </p>
      )}

      <form onSubmit={onSubmit} className="space-y-6">
        <Section title="Store details" hint="Shown to customers on your store page and on your products.">
          <FormField label="Store name" required maxLength={80} value={form.store_name} onChange={set("store_name")} />
          <label className="block text-sm">
            <span className="mb-1 block font-medium text-gray-700">About your store (optional)</span>
            <textarea
              rows={3}
              maxLength={1000}
              value={form.description}
              onChange={set("description")}
              className="w-full rounded border border-gray-300 px-3 py-2 outline-none focus:border-brand focus:ring-1 focus:ring-brand"
            />
          </label>
          <div className="flex items-center gap-4">
            <div className="h-16 w-16 shrink-0 overflow-hidden rounded bg-gray-100">
              {logo ? (
                <img src={URL.createObjectURL(logo)} alt="" className="h-full w-full object-cover" />
              ) : (
                !removeLogo && store?.logo_url && <img src={store.logo_url} alt="" className="h-full w-full object-cover" />
              )}
            </div>
            <div className="space-y-1 text-sm">
              <label className="block font-medium text-gray-700">Logo (JPEG, PNG or WEBP, max 5 MB)</label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => {
                  setLogo(e.target.files[0] || null);
                  setRemoveLogo(false);
                }}
              />
              {store?.logo_url && !logo && (
                <label className="flex items-center gap-2 text-gray-600">
                  <input type="checkbox" checked={removeLogo} onChange={(e) => setRemoveLogo(e.target.checked)} />
                  Remove current logo
                </label>
              )}
            </div>
          </div>
        </Section>

        <Section title="Pickup address and contact" hint="Private. Used to collect orders from you.">
          <FormField label="Support phone (10 digits)" required maxLength={10} inputMode="numeric" value={form.support_phone} onChange={set("support_phone")} />
          <FormField label="Address line 1" required maxLength={200} value={form.address_line1} onChange={set("address_line1")} />
          <FormField label="Address line 2 (optional)" maxLength={200} value={form.address_line2} onChange={set("address_line2")} />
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
        </Section>

        <Section title="Business and bank details" hint="Private. Encrypted when saved. We never show the full numbers again.">
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              label={store?.pan_masked ? `PAN (saved: ${store.pan_masked})` : "PAN"}
              maxLength={10}
              placeholder={store?.pan_masked ? "Leave blank to keep" : "ABCDE1234F"}
              value={form.pan_number}
              onChange={set("pan_number")}
            />
            <FormField label="GSTIN (optional)" maxLength={15} value={form.gst_number} onChange={set("gst_number")} />
            <FormField label="Account holder name" maxLength={120} value={form.bank_account_holder} onChange={set("bank_account_holder")} />
            <FormField label="Bank name" maxLength={100} value={form.bank_name} onChange={set("bank_name")} />
            <FormField
              label={store?.bank_account_masked ? `Account number (saved: ${store.bank_account_masked})` : "Account number"}
              inputMode="numeric"
              maxLength={18}
              placeholder={store?.bank_account_masked ? "Leave blank to keep" : ""}
              value={form.bank_account_number}
              onChange={set("bank_account_number")}
            />
            <FormField label="IFSC code" maxLength={11} value={form.bank_ifsc} onChange={set("bank_ifsc")} />
          </div>
          {sensitiveChanged && (
            <div className="rounded border border-yellow-300 bg-yellow-50 p-3">
              <FormField
                label="Confirm your password to save PAN or bank changes"
                type="password"
                autoComplete="current-password"
                required
                value={form.password}
                onChange={set("password")}
              />
            </div>
          )}
        </Section>

        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <button disabled={busy} className="rounded bg-accent px-8 py-2 font-semibold text-white disabled:opacity-60">
          {busy ? "Saving..." : store ? "Save changes" : "Create my store"}
        </button>
      </form>
    </div>
  );
}
