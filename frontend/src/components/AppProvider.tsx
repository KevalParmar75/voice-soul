"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Theme, defineTheme } from "@astryxdesign/core/theme";
import { themes, defaultThemeSlug, type ThemeSlug } from "@/astryx-themes";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_STORAGE_KEY = "svw_auth_token";
const MODE_STORAGE_KEY = "svw_color_mode";

export type AuthUser = {
  id: string;
  email: string;
  name: string;
  created_at?: string;
};

type ColorMode = "light" | "dark" | "system";

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  backendOk: boolean | null;
  sarvamLive: boolean;
  colorMode: ColorMode;
  themeSlug: ThemeSlug;
  setColorMode: (mode: ColorMode) => void;
  setThemeSlug: (slug: ThemeSlug) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name: string) => Promise<void>;
  logout: () => Promise<void>;
  authFetch: (path: string, init?: RequestInit) => Promise<Response>;
  isAuthDialogOpen: boolean;
  authDialogTab: "login" | "register";
  openAuthDialog: (tab?: "login" | "register") => void;
  closeAuthDialog: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function useApp() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}

const brandThemeCache = new Map<ThemeSlug, ReturnType<typeof defineTheme>>();

function getSarvamTheme(slug: ThemeSlug) {
  const cached = brandThemeCache.get(slug);
  if (cached) return cached;
  const extended = defineTheme({
    name: `sarvam-${slug}`,
    extends: themes[slug],
    tokens: {
      "--color-background-body": ["#F6F6FB", "#15132B"],
      "--color-background-surface": ["#FFFFFF", "#1B1836"],
      "--color-background-card": ["#FFFFFF", "#1B1836"],
      "--color-background-muted": ["#EBEBF5", "#231F44"],
      "--color-border": ["#CFCDE3", "#36325F"],
      "--color-border-emphasized": ["#8D89B5", "#534D8C"],
      "--color-text-primary": ["#15132B", "#F4F5FA"],
      "--color-text-secondary": ["#4A476E", "#B9B8D6"],
      "--color-accent": ["#FF8A2A", "#FF8A2A"],
      "--color-text-accent": ["#A44200", "#FFA255"],
      "--color-on-accent": ["#15132B", "#15132B"],
      "--font-family-body":
        "var(--font-anek-latin), var(--font-anek-devanagari), var(--font-anek-gujarati), var(--font-anek-tamil), var(--font-anek-telugu), var(--font-anek-kannada), var(--font-anek-bangla), var(--font-anek-malayalam), var(--font-anek-gurmukhi), system-ui, sans-serif",
      "--font-family-heading":
        "var(--font-anek-latin), var(--font-anek-devanagari), var(--font-anek-gujarati), var(--font-anek-tamil), var(--font-anek-telugu), var(--font-anek-kannada), var(--font-anek-bangla), var(--font-anek-malayalam), var(--font-anek-gurmukhi), system-ui, sans-serif",
      "--font-family-code":
        "var(--font-mono), ui-monospace, SFMono-Regular, monospace",
    },
  });
  brandThemeCache.set(slug, extended);
  return extended;
}

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [sarvamLive, setSarvamLive] = useState(false);
  const [colorMode, setColorModeState] = useState<ColorMode>("dark");
  const [themeSlug, setThemeSlug] = useState<ThemeSlug>(defaultThemeSlug);
  const [isAuthDialogOpen, setIsAuthDialogOpen] = useState(false);
  const [authDialogTab, setAuthDialogTab] = useState<"login" | "register">("login");

  const setColorMode = useCallback((mode: ColorMode) => {
    setColorModeState(mode);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(MODE_STORAGE_KEY, mode);
    }
  }, []);

  useEffect(() => {
    const resolved =
      colorMode === "system"
        ? window.matchMedia("(prefers-color-scheme: light)").matches
          ? "light"
          : "dark"
        : colorMode;
    document.documentElement.setAttribute("data-svw-mode", resolved);
  }, [colorMode]);

  const openAuthDialog = useCallback((tab: "login" | "register" = "login") => {
    setAuthDialogTab(tab);
    setIsAuthDialogOpen(true);
  }, []);

  const closeAuthDialog = useCallback(() => {
    setIsAuthDialogOpen(false);
  }, []);

  const authFetch = useCallback(
    async (path: string, init: RequestInit = {}) => {
      const headers = new Headers(init.headers);
      const activeToken =
        token ||
        (typeof window !== "undefined"
          ? window.localStorage.getItem(TOKEN_STORAGE_KEY)
          : null);
      if (activeToken) {
        headers.set("Authorization", `Bearer ${activeToken}`);
      }
      return fetch(`${API_URL}${path}`, { ...init, headers });
    },
    [token]
  );

  useEffect(() => {
    const savedMode = window.localStorage.getItem(MODE_STORAGE_KEY) as ColorMode | null;
    if (savedMode === "light" || savedMode === "dark" || savedMode === "system") {
      setColorModeState(savedMode);
    } else {
      document.documentElement.setAttribute("data-svw-mode", "dark");
    }

    const storedToken = window.localStorage.getItem(TOKEN_STORAGE_KEY);
    async function bootstrap() {
      try {
        const healthRes = await fetch(`${API_URL}/api/health`);
        setBackendOk(healthRes.ok);
        if (healthRes.ok) {
          const healthData = await healthRes.json();
          setSarvamLive(Boolean(healthData.sarvam_configured));
        }
      } catch {
        setBackendOk(false);
      }

      if (storedToken) {
        try {
          const meRes = await fetch(`${API_URL}/api/auth/me`, {
            headers: { Authorization: `Bearer ${storedToken}` },
          });
          if (meRes.ok) {
            const meData = await meRes.json();
            setToken(storedToken);
            setUser(meData.user);
          } else {
            window.localStorage.removeItem(TOKEN_STORAGE_KEY);
          }
        } catch {
          // ignore transient network failure
        }
      }
      setIsLoading(false);
    }

    bootstrap();
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await fetch(`${API_URL}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Invalid email or password.");
    }
    window.localStorage.setItem(TOKEN_STORAGE_KEY, data.token);
    setToken(data.token);
    setUser(data.user);
    setIsAuthDialogOpen(false);
  }, []);

  const register = useCallback(
    async (email: string, password: string, name: string) => {
      const res = await fetch(`${API_URL}/api/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, name }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Could not create account.");
      }
      window.localStorage.setItem(TOKEN_STORAGE_KEY, data.token);
      setToken(data.token);
      setUser(data.user);
      setIsAuthDialogOpen(false);
    },
    []
  );

  const logout = useCallback(async () => {
    if (token) {
      try {
        await fetch(`${API_URL}/api/auth/logout`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        });
      } catch {
        // ignore network errors on logout
      }
    }
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, [token]);

  const activeTheme = useMemo(() => getSarvamTheme(themeSlug), [themeSlug]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isLoading,
      backendOk,
      sarvamLive,
      colorMode,
      themeSlug,
      setColorMode,
      setThemeSlug,
      login,
      register,
      logout,
      authFetch,
      isAuthDialogOpen,
      authDialogTab,
      openAuthDialog,
      closeAuthDialog,
    }),
    [
      user,
      token,
      isLoading,
      backendOk,
      sarvamLive,
      colorMode,
      themeSlug,
      setColorMode,
      login,
      register,
      logout,
      authFetch,
      isAuthDialogOpen,
      authDialogTab,
      openAuthDialog,
      closeAuthDialog,
    ]
  );

  return (
    <AuthContext.Provider value={value}>
      <Theme theme={activeTheme} mode={colorMode}>
        {children}
      </Theme>
    </AuthContext.Provider>
  );
}
