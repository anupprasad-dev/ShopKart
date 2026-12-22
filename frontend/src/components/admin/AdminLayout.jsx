import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { ROLE_LABEL } from "../../utils/roles";

const LINKS = [
  { to: "/admin", label: "Dashboard", end: true },
  { to: "/admin/users", label: "Users" },
  { to: "/admin/orders", label: "Orders" },
  { to: "/admin/cash", label: "Partner Cash" },
  { to: "/admin/payouts", label: "Seller Payouts" },
  { to: "/admin/reports", label: "Reports" },
  { to: "/admin/products", label: "Product Review" },
  { to: "/admin/reviews", label: "Reviews" },
  { to: "/admin/categories", label: "Categories" },
];

// Layout for the Admin Panel (sidebar). Used by both Staff and Admin.
export default function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  const linkClass = ({ isActive }) =>
    `block whitespace-nowrap rounded px-3 py-2 text-sm font-medium ${
      isActive ? "bg-white/15 text-white" : "text-slate-300 hover:bg-white/10"
    }`;

  return (
    <div className="min-h-screen md:flex">
      <aside className="bg-slate-900 text-white md:min-h-screen md:w-56 md:shrink-0">
        <Link to="/admin" className="block px-4 py-3 text-lg font-bold italic">
          Shop<span className="text-yellow-300">Kart</span>
          <span className="block text-xs font-normal not-italic text-slate-400">
            {user.role === "admin" ? "Admin Panel" : "Staff Panel"}
          </span>
        </Link>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:block md:space-y-1 md:px-3">
          {LINKS.map((l) => (
            <NavLink key={l.to} to={l.to} end={l.end} className={linkClass}>
              {l.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center justify-end gap-4 border-b bg-white px-4 py-2 text-sm">
          <Link to="/" className="font-medium text-brand">View store</Link>
          <span>
            {user.full_name}
            <span className="ml-2 rounded bg-gray-100 px-2 py-0.5 text-xs">{ROLE_LABEL[user.role]}</span>
          </span>
          <button onClick={onLogout} className="rounded bg-brand px-3 py-1 font-medium text-white">
            Logout
          </button>
        </header>
        <main className="p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
