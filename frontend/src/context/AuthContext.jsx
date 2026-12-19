import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { refreshAccess, setAccessToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // On page reload, restore the session from the refresh cookie
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await refreshAccess();
        const { data } = await api.get("/auth/me/");
        if (active) setUser(data);
      } catch {
        /* not logged in, that is fine */
      } finally {
        if (active) setLoading(false);
      }
    })();

    const onForcedLogout = () => setUser(null);
    window.addEventListener("auth:logout", onForcedLogout);
    return () => {
      active = false;
      window.removeEventListener("auth:logout", onForcedLogout);
    };
  }, []);

  const login = useCallback(async (email, password) => {
    const { data } = await api.post("/auth/login/", { email, password });
    setAccessToken(data.access);
    setUser(data.user);
    return data.user;
  }, []);

  const register = useCallback((payload) => api.post("/auth/register/", payload), []);

  const logout = useCallback(async () => {
    try {
      await api.post("/auth/logout/");
    } catch {
      /* the cookie is cleared anyway */
    }
    setAccessToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, setUser, loading, login, register, logout }),
    [user, loading, login, register, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
