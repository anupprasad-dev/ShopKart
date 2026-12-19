import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import FormField from "../components/FormField";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../utils/errors";

const ROLES = [
  { value: "customer", label: "Customer (I want to buy)" },
  { value: "seller", label: "Seller (I want to sell)" },
  { value: "delivery", label: "Delivery Partner" },
];

export default function Register() {
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    role: "customer",
    full_name: "",
    email: "",
    phone: "",
    password: "",
    password2: "",
  });
  const [error, setError] = useState("");
  const [done, setDone] = useState(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form);
      if (form.role === "customer") {
        navigate("/login", { replace: true });
      } else {
        setDone(form.role);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="max-w-md mx-auto mt-12 rounded-lg bg-white p-8 shadow text-center">
        <h1 className="mb-3 text-2xl font-bold">Your account has been created</h1>
        <p className="text-gray-600">
          Your {done === "seller" ? "Seller" : "Delivery Partner"} account will be reviewed by the
          ShopKart team. You can start working once it is approved. You can log in now.
        </p>
        <Link to="/login" className="mt-5 inline-block rounded bg-accent px-5 py-2 font-semibold text-white">
          Login
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-md mx-auto mt-10 rounded-lg bg-white p-8 shadow">
      <h1 className="mb-6 text-2xl font-bold">Create an account</h1>
      <form onSubmit={onSubmit} className="space-y-4">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-700">I am a</span>
          <select
            value={form.role}
            onChange={set("role")}
            className="w-full rounded border border-gray-300 px-3 py-2"
          >
            {ROLES.map((r) => (
              <option key={r.value} value={r.value}>{r.label}</option>
            ))}
          </select>
        </label>
        <FormField label="Full name" required value={form.full_name} onChange={set("full_name")} />
        <FormField label="Email" type="email" autoComplete="email" required value={form.email} onChange={set("email")} />
        <FormField
          label="Mobile number (10 digits)"
          type="tel"
          inputMode="numeric"
          maxLength={10}
          required
          value={form.phone}
          onChange={set("phone")}
        />
        <FormField
          label="Password (minimum 8 characters)"
          type="password"
          autoComplete="new-password"
          required
          value={form.password}
          onChange={set("password")}
        />
        <FormField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          required
          value={form.password2}
          onChange={set("password2")}
        />
        {error && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <button
          disabled={busy}
          className="w-full rounded bg-accent py-2 font-semibold text-white disabled:opacity-60"
        >
          {busy ? "Please wait..." : "Sign up"}
        </button>
      </form>
      <p className="mt-4 text-sm text-gray-600">
        Already have an account? <Link to="/login" className="text-brand font-medium">Login</Link>
      </p>
    </div>
  );
}
