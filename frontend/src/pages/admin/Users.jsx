import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../../api/client";
import FormField from "../../components/FormField";
import StoreDetailsModal from "../../components/admin/StoreDetailsModal";
import Pagination from "../../components/Pagination";
import { useAuth } from "../../context/AuthContext";
import { getErrorMessage } from "../../utils/errors";
import { formatDate } from "../../utils/format";
import { ROLE_LABEL } from "../../utils/roles";

const ROLE_TABS = [
  { value: "", label: "All" },
  { value: "customer", label: "Customers" },
  { value: "seller", label: "Sellers" },
  { value: "delivery", label: "Delivery Partners" },
  { value: "staff", label: "Staff", adminOnly: true },
];

const EMPTY_STAFF = { full_name: "", email: "", phone: "", password: "" };

export default function Users() {
  const { user: me } = useAuth();
  const isAdmin = me.role === "admin";
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("search") || "");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [staffForm, setStaffForm] = useState(EMPTY_STAFF);
  const [formError, setFormError] = useState("");
  const [storeUserId, setStoreUserId] = useState(null); // seller whose store is open in the modal

  const role = params.get("role") || "";
  const pendingOnly = params.get("is_approved") === "false";
  const page = Number(params.get("page") || 1);
  const paramString = params.toString();

  const load = useCallback(() => {
    return api
      .get(`/admin/users/?${paramString}`)
      .then((res) => {
        setData(res.data);
        setError("");
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, [paramString]);

  useEffect(() => {
    load();
  }, [load]);

  const update = (changes) => {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([key, value]) => {
      if (value === "" || value == null) next.delete(key);
      else next.set(key, value);
    });
    if (!("page" in changes)) next.delete("page");
    setParams(next);
  };

  const change = async (u, body, confirmText) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusyId(u.id);
    setNotice("");
    try {
      await api.patch(`/admin/users/${u.id}/`, body);
      await load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const createStaff = async (e) => {
    e.preventDefault();
    setFormError("");
    try {
      await api.post("/admin/users/", staffForm);
      setStaffForm(EMPTY_STAFF);
      setShowForm(false);
      setNotice("Staff member created. They can log in with the email and password you set.");
      await load();
    } catch (err) {
      setFormError(getErrorMessage(err));
    }
  };

  // Staff can only manage customers, sellers and delivery partners. Admin accounts and yourself are never editable.
  const canManage = (u) => u.role !== "admin" && u.id !== me.id && (isAdmin || u.role !== "staff");
  const needsApproval = (u) => u.role === "seller" || u.role === "delivery";

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Users</h1>
        {isAdmin && (
          <button onClick={() => setShowForm((v) => !v)} className="rounded bg-brand px-4 py-2 text-sm font-semibold text-white">
            {showForm ? "Close" : "+ Add staff member"}
          </button>
        )}
      </div>

      {notice && <p className="rounded bg-green-50 px-3 py-2 text-sm text-green-700">{notice}</p>}

      {showForm && (
        <form onSubmit={createStaff} className="grid gap-4 rounded-lg bg-white p-5 shadow-sm sm:grid-cols-2">
          <FormField label="Full name" required value={staffForm.full_name} onChange={(e) => setStaffForm({ ...staffForm, full_name: e.target.value })} />
          <FormField label="Email" type="email" required value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} />
          <FormField label="Mobile number (optional)" maxLength={10} value={staffForm.phone} onChange={(e) => setStaffForm({ ...staffForm, phone: e.target.value })} />
          <FormField label="Temporary password" type="password" autoComplete="new-password" required value={staffForm.password} onChange={(e) => setStaffForm({ ...staffForm, password: e.target.value })} />
          {formError && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700 sm:col-span-2">{formError}</p>}
          <div className="sm:col-span-2">
            <button className="rounded bg-accent px-5 py-2 font-semibold text-white">Create staff member</button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        {ROLE_TABS.filter((t) => !t.adminOnly || isAdmin).map((t) => (
          <button
            key={t.value}
            onClick={() => update({ role: t.value })}
            className={`rounded-full border px-3 py-1 text-sm ${role === t.value ? "border-brand bg-brand text-white" : "bg-white"}`}
          >
            {t.label}
          </button>
        ))}
        <label className="ml-2 flex items-center gap-1 text-sm">
          <input
            type="checkbox"
            checked={pendingOnly}
            onChange={(e) => update({ is_approved: e.target.checked ? "false" : "" })}
          />
          Waiting for approval
        </label>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            update({ search: search.trim() });
          }}
          className="ml-auto flex"
        >
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, email, phone"
            className="rounded-l border px-3 py-1.5 text-sm"
          />
          <button className="rounded-r bg-brand px-3 text-sm font-medium text-white">Search</button>
        </form>
      </div>

      {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {data && data.results.length === 0 && (
        <div className="rounded-lg bg-white py-14 text-center text-gray-500 shadow-sm">No users found.</div>
      )}

      {data && data.results.length > 0 && (
        <div className="overflow-x-auto rounded-lg bg-white shadow-sm">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-gray-50 text-gray-600">
              <tr>
                <th className="p-3">Name</th>
                <th className="p-3">Contact</th>
                <th className="p-3">Role</th>
                <th className="p-3">Status</th>
                <th className="p-3">Joined</th>
                <th className="p-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.results.map((u) => (
                <tr key={u.id} className="border-b align-top last:border-0">
                  <td className="p-3 font-medium">{u.full_name}</td>
                  <td className="p-3">
                    <p>{u.email}</p>
                    <p className="text-xs text-gray-500">{u.phone || "-"}</p>
                  </td>
                  <td className="p-3">{ROLE_LABEL[u.role]}</td>
                  <td className="space-y-1 p-3">
                    {!u.is_active ? (
                      <span className="rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">Blocked</span>
                    ) : needsApproval(u) && !u.is_approved ? (
                      <span className="rounded bg-yellow-100 px-2 py-0.5 text-xs font-medium text-yellow-800">Waiting for approval</span>
                    ) : (
                      <span className="rounded bg-green-100 px-2 py-0.5 text-xs font-medium text-green-700">
                        {needsApproval(u) ? "Approved" : "Active"}
                      </span>
                    )}
                  </td>
                  <td className="p-3 text-gray-600">{formatDate(u.date_joined)}</td>
                  <td className="p-3">
                    {canManage(u) ? (
                      <div className="flex flex-wrap gap-2">
                        {u.role === "seller" && (
                          <button
                            onClick={() => setStoreUserId(u.id)}
                            className="rounded border border-brand px-3 py-1 text-xs font-medium text-brand"
                          >
                            Store
                          </button>
                        )}
                        {needsApproval(u) &&
                          (u.is_approved ? (
                            <button
                              disabled={busyId === u.id}
                              onClick={() => change(u, { is_approved: false }, `Revoke approval for ${u.full_name}? They will not be able to work until approved again.`)}
                              className="rounded border px-3 py-1 text-xs font-medium"
                            >
                              Revoke approval
                            </button>
                          ) : (
                            <button
                              disabled={busyId === u.id}
                              onClick={() => change(u, { is_approved: true })}
                              className="rounded bg-green-600 px-3 py-1 text-xs font-medium text-white"
                            >
                              Approve
                            </button>
                          ))}
                        {u.is_active ? (
                          <button
                            disabled={busyId === u.id}
                            onClick={() => change(u, { is_active: false }, `Block ${u.full_name}? They will be logged out immediately.`)}
                            className="rounded border border-red-600 px-3 py-1 text-xs font-medium text-red-600"
                          >
                            Block
                          </button>
                        ) : (
                          <button
                            disabled={busyId === u.id}
                            onClick={() => change(u, { is_active: true })}
                            className="rounded border px-3 py-1 text-xs font-medium"
                          >
                            Unblock
                          </button>
                        )}
                      </div>
                    ) : (
                      <span className="text-gray-400">-</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} count={data.count} onChange={(p) => update({ page: p })} />}
      {storeUserId && (
        <StoreDetailsModal userId={storeUserId} canEditCommission={isAdmin} onClose={() => setStoreUserId(null)} />
      )}
    </div>
  );
}
