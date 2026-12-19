import { useEffect, useState } from "react";
import api from "../../api/client";
import { getErrorMessage } from "../../utils/errors";

const Row = ({ label, value }) => (
  <div className="flex justify-between gap-4 border-b py-1.5 text-sm last:border-0">
    <dt className="text-gray-500">{label}</dt>
    <dd className="text-right font-medium">{value || "-"}</dd>
  </div>
);

// Shows a seller's store details to Staff and Admin. Secrets arrive already masked from the server.
// Only an Admin can change the commission rate.
export default function StoreDetailsModal({ userId, canEditCommission, onClose }) {
  const [store, setStore] = useState(null);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [rate, setRate] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .get(`/admin/users/${userId}/store/`)
      .then((res) => {
        setStore(res.data);
        setRate(res.data.commission_percent);
      })
      .catch((err) => {
        if (err.response?.status === 404) setMissing(true);
        else setError(getErrorMessage(err));
      });
  }, [userId]);

  const saveRate = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const { data } = await api.patch(`/admin/users/${userId}/store/`, { commission_percent: rate });
      setStore(data);
      setRate(data.commission_percent);
      setNotice("Commission updated. It applies to new orders only.");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-lg bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-bold">Store details</h2>
          <button onClick={onClose} className="text-2xl leading-none text-gray-500" aria-label="Close">&times;</button>
        </div>

        {!store && !missing && !error && <p className="py-6 text-center text-gray-500">Loading...</p>}
        {missing && <p className="py-6 text-center text-gray-600">This seller has not set up their store yet.</p>}
        {error && <p className="mb-3 rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

        {store && (
          <>
            <dl>
              <Row label="Store" value={store.store_name} />
              <Row label="Seller" value={`${store.seller_name} (${store.seller_email})`} />
              <Row label="Support phone" value={store.support_phone} />
              <Row
                label="Pickup address"
                value={[store.address_line1, store.address_line2, store.city, store.state, store.pincode].filter(Boolean).join(", ")}
              />
              <Row label="PAN" value={store.pan_masked} />
              <Row label="GSTIN" value={store.gst_number} />
              <Row label="Account holder" value={store.bank_account_holder} />
              <Row label="Bank" value={store.bank_name} />
              <Row label="Account number" value={store.bank_account_masked} />
              <Row label="IFSC" value={store.bank_ifsc} />
              <Row label="Ready to sell" value={store.is_complete ? "Yes" : "No"} />
              <Row label="Ready for payouts" value={store.payout_ready ? "Yes" : "No"} />
            </dl>

            <form onSubmit={saveRate} className="mt-4 rounded bg-gray-50 p-3">
              <label className="block text-sm font-medium text-gray-700">Commission (% kept by ShopKart)</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="number"
                  min="0"
                  max="50"
                  step="0.01"
                  required
                  disabled={!canEditCommission}
                  value={rate}
                  onChange={(e) => setRate(e.target.value)}
                  className="w-28 rounded border px-3 py-1.5 text-sm disabled:bg-gray-100"
                />
                {canEditCommission ? (
                  <button disabled={busy} className="rounded bg-brand px-4 py-1.5 text-sm font-medium text-white disabled:opacity-60">
                    Save
                  </button>
                ) : (
                  <span className="self-center text-xs text-gray-500">Only an Admin can change this.</span>
                )}
              </div>
              {notice && <p className="mt-2 text-sm text-green-700">{notice}</p>}
            </form>
          </>
        )}
      </div>
    </div>
  );
}
