import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import FormField from "../components/FormField";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../utils/errors";
import { homeFor } from "../utils/roles";

export default function Login() {
  const { user, login } = useAuth();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Once logged in, go back to the page the user wanted, or to their own home
  // (Admin/Staff -> /admin, Seller -> /seller/products, everyone else -> /)
  if (user) return <Navigate to={location.state?.from?.pathname || homeFor(user)} replace />;

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(form.email, form.password);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-md mx-auto mt-12 rounded-lg bg-white p-8 shadow">
      <h1 className="mb-6 text-2xl font-bold">Login</h1>
      <form onSubmit={onSubmit} className="space-y-4">
        <FormField
          label="Email"
          type="email"
          autoComplete="email"
          required
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={form.password}
          onChange={(e) => setForm({ ...form, password: e.target.value })}
        />
        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <button
          disabled={busy}
          className="w-full rounded bg-accent py-2 font-semibold text-white disabled:opacity-60"
        >
          {busy ? "Please wait..." : "Login"}
        </button>
      </form>
      <p className="mt-4 text-sm text-gray-600">
        New to ShopKart? <Link to="/register" className="text-brand font-medium">Create an account</Link>
      </p>
    </div>
  );
}
