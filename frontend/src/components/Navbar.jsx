import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const ROLE_LABEL = {
  customer: "Customer",
  seller: "Seller",
  delivery: "Delivery Partner",
  staff: "Staff",
  admin: "Admin",
};

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <header className="bg-brand text-white">
      <nav className="max-w-6xl mx-auto flex items-center justify-between px-4 h-14">
        <Link to="/" className="text-xl font-bold italic">
          Shop<span className="text-yellow-300">Kart</span>
        </Link>
        <div className="flex items-center gap-4 text-sm">
          {user ? (
            <>
              <span className="hidden sm:inline">
                {user.full_name}{" "}
                <span className="ml-1 rounded bg-white/20 px-2 py-0.5 text-xs">
                  {ROLE_LABEL[user.role]}
                </span>
              </span>
              <Link to="/profile" className="hover:underline">Profile</Link>
              <button onClick={onLogout} className="rounded bg-white text-brand px-3 py-1 font-medium">
                Logout
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="hover:underline">Login</Link>
              <Link to="/register" className="rounded bg-white text-brand px-3 py-1 font-medium">
                Sign up
              </Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}
