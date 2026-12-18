import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { setAuthTokens } from '../services/api';
import { authApi } from '../services/endpoints';
import type { User } from '../types';

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: { full_name: string; email: string; password: string; job_title?: string }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  setUser: React.Dispatch<React.SetStateAction<User | null>>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function readCsrfCookie(): string | null {
  if (typeof document === 'undefined') return null;
  const match = document.cookie.match(/(^| )devtrack_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[2]) : null;
}

let inflightRestore: Promise<Awaited<ReturnType<typeof authApi.refresh>> | null> | null = null;

function restoreSessionOnce(csrf: string) {
  if (!inflightRestore) {
    inflightRestore = authApi
      .refresh(csrf)
      .catch(() => null)
      .finally(() => {
        // Clear after microtask window so StrictMode remounts reuse the same promise
        // while a future genuine reload runs fresh.
        window.setTimeout(() => {
          inflightRestore = null;
        }, 500);
      });
  }
  return inflightRestore;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const queryClient = useQueryClient();

  const clearSession = useCallback(() => {
    setAuthTokens(null, null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  // Attempt silent session restoration via HttpOnly refresh cookie + CSRF cookie
  useEffect(() => {
    let active = true;
    const restoreSession = async () => {
      const csrf = readCsrfCookie();
      if (!csrf) {
        if (active) setIsLoading(false);
        return;
      }
      try {
        const res = await restoreSessionOnce(csrf);
        if (!active) return;
        if (res) {
          setAuthTokens(res.access_token, res.csrf_token);
          setUser(res.user);
        } else {
          setAuthTokens(null, null);
        }
      } finally {
        if (active) setIsLoading(false);
      }
    };
    restoreSession();

    const handleUnauthorized = () => clearSession();
    window.addEventListener('devtrack:unauthorized', handleUnauthorized);
    return () => {
      active = false;
      window.removeEventListener('devtrack:unauthorized', handleUnauthorized);
    };
  }, [clearSession]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    setAuthTokens(res.access_token, res.csrf_token);
    setUser(res.user);
  }, []);

  const register = useCallback(
    async (payload: { full_name: string; email: string; password: string; job_title?: string }) => {
      const res = await authApi.register(payload);
      setAuthTokens(res.access_token, res.csrf_token);
      setUser(res.user);
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const refreshUser = useCallback(async () => {
    const latest = await authApi.me();
    setUser(latest);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: !!user,
        login,
        register,
        logout,
        refreshUser,
        setUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
