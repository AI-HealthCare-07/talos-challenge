import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, hasToken, setToken } from "./api";
import type { User } from "./types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (token: string) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
}

const Ctx = createContext<AuthState>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    try {
      setUser(await api<User>("/users/me"));
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    // 새로고침해도 Refresh 쿠키가 있으면 로그인 유지
    (async () => {
      if (!hasToken()) {
        try {
          const res = await fetch("/api/v1/auth/token/refresh", { credentials: "include" });
          if (res.ok) setToken((await res.json()).access_token);
        } catch {
          /* 오프라인 */
        }
      }
      if (hasToken()) await reload();
      setLoading(false);
    })();
    const out = () => setUser(null);
    window.addEventListener("ruka:logout", out);
    return () => window.removeEventListener("ruka:logout", out);
  }, [reload]);

  const login = useCallback(
    async (token: string) => {
      setToken(token);
      await reload();
    },
    [reload],
  );

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      /* 이미 만료 */
    }
    setToken(null);
    setUser(null);
  }, []);

  return <Ctx.Provider value={{ user, loading, login, logout, reload }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
