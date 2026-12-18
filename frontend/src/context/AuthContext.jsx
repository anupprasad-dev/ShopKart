import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { refreshAccess, setAccessToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // Page reload hele cookie ru session pheri anibaku
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await refreshAccess();
        const { data } = await api.get("/auth/me/");
        if (active) setUser(data);
      } catch {
        /* login nahi, thik achhi */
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
      /* cookie clear hela */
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
