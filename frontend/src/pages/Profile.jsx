import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/client";
import FormField from "../components/FormField";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../utils/errors";

export default function Profile() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ full_name: user.full_name, phone: user.phone });
  const [pw, setPw] = useState({ old_password: "", new_password: "" });
  const [msg, setMsg] = useState({ profile: "", password: "" });
  const [err, setErr] = useState({ profile: "", password: "" });

  const saveProfile = async (e) => {
    e.preventDefault();
    setMsg((m) => ({ ...m, profile: "" }));
    setErr((x) => ({ ...x, profile: "" }));
    try {
      const { data } = await api.patch("/auth/me/", form);
      setUser(data);
      setMsg((m) => ({ ...m, profile: "Saved." }));
    } catch (error) {
      setErr((x) => ({ ...x, profile: getErrorMessage(error) }));
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    setMsg((m) => ({ ...m, password: "" }));
    setErr((x) => ({ ...x, password: "" }));
    try {
      await api.post("/auth/change-password/", pw);
      setPw({ old_password: "", new_password: "" });
      setMsg((m) => ({ ...m, password: "Password changed successfully." }));
    } catch (error) {
      setErr((x) => ({ ...x, password: getErrorMessage(error) }));
    }
  };

  return (
    <div className="max-w-2xl mx-auto mt-8 space-y-6 px-4 pb-10">
      <section className="rounded-lg bg-white p-6 shadow">
        <h1 className="mb-1 text-xl font-bold">My Profile</h1>
        <p className="mb-4 text-sm text-gray-500">
          {user.email} · {user.role}
          {["seller", "delivery"].includes(user.role) && (
            <span className={`ml-2 rounded px-2 py-0.5 text-xs ${user.is_approved ? "bg-green-100 text-green-700" : "bg-yellow-100 text-yellow-800"}`}>
              {user.is_approved ? "Approved" : "Approval pending"}
            </span>
          )}
        </p>
        {user.role === "customer" && (
          <p className="mb-4 text-sm">
            <Link to="/account/addresses" className="font-medium text-brand">Manage my delivery addresses</Link>
          </p>
        )}
        <form onSubmit={saveProfile} className="space-y-4">
          <FormField label="Full name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <FormField label="Mobile number" maxLength={10} required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          {err.profile && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{err.profile}</p>}
          {msg.profile && <p className="text-sm text-green-700">{msg.profile}</p>}
          <button className="rounded bg-brand px-5 py-2 font-semibold text-white">Save</button>
        </form>
      </section>

      <section className="rounded-lg bg-white p-6 shadow">
        <h2 className="mb-4 text-lg font-bold">Change password</h2>
        <form onSubmit={changePassword} className="space-y-4">
          <FormField label="Current password" type="password" autoComplete="current-password" required value={pw.old_password} onChange={(e) => setPw({ ...pw, old_password: e.target.value })} />
          <FormField label="New password" type="password" autoComplete="new-password" required value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
          {err.password && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{err.password}</p>}
          {msg.password && <p className="text-sm text-green-700">{msg.password}</p>}
          <button className="rounded bg-brand px-5 py-2 font-semibold text-white">Change password</button>
        </form>
      </section>
    </div>
  );
}
