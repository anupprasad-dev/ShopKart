import { useEffect, useState } from "react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function Home() {
  const { user } = useAuth();
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api
      .get("/health/")
      .then((res) => setHealth(res.data))
      .catch(() => setError(true));
  }, []);

  return (
    <div className="flex flex-col items-center gap-4 pt-16">
      <h1 className="text-4xl font-bold text-brand">
        Shop<span className="text-accent">Kart</span>
      </h1>
      <p className="text-gray-600">
        {user ? `Namaskar, ${user.full_name}!` : "Step 2: Login ebam Register taiyar."}
      </p>

      <div className="rounded-lg bg-white shadow px-6 py-4 text-sm">
        {error && <p className="text-red-600">Backend connect hela nahi. Django chalichi ki?</p>}
        {!error && !health && <p>Checking backend...</p>}
        {health && (
          <ul className="space-y-1">
            <li>Backend: <b className="text-green-600">{health.status}</b></li>
            <li>
              Database:{" "}
              <b className={health.database ? "text-green-600" : "text-red-600"}>
                {health.database ? "connected" : "not connected"}
              </b>
            </li>
          </ul>
        )}
      </div>
    </div>
  );
}
