import { useState } from "react";
import { getErrorMessage } from "../utils/errors";

// "Cancel" button that opens a small reason form. onConfirm(reason) must return a promise.
export default function CancelBox({ onConfirm, reasonRequired = false, label = "Cancel order" }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!open) {
    return (
      <button onClick={() => setOpen(true)} className="rounded border border-red-300 px-3 py-1 text-sm font-medium text-red-600">
        {label}
      </button>
    );
  }

  const submit = async (e) => {
    e.preventDefault();
    if (reasonRequired && !reason.trim()) return setError("Please give a reason.");
    setBusy(true);
    setError("");
    try {
      await onConfirm(reason.trim());
      setOpen(false);
      setReason("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="w-full max-w-sm space-y-2 rounded border border-red-200 bg-red-50 p-3 text-sm">
      <label className="block font-medium">
        Reason{reasonRequired ? "" : " (optional)"}
        <input
          value={reason}
          maxLength={200}
          onChange={(e) => setReason(e.target.value)}
          className="mt-1 w-full rounded border bg-white px-2 py-1.5 font-normal"
        />
      </label>
      {error && <p className="text-red-700">{error}</p>}
      <div className="flex gap-2">
        <button disabled={busy} className="rounded bg-red-600 px-3 py-1 font-medium text-white disabled:opacity-50">
          {busy ? "Cancelling..." : "Yes, cancel"}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="rounded border bg-white px-3 py-1">
          Keep it
        </button>
      </div>
    </form>
  );
}
