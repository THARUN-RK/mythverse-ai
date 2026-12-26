import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { fetchCurrentUser, loginAccount, registerAccount } from '../api/auth';
import { getStoredToken, setStoredToken } from '../api/client';
import { AuthContext } from './auth-context';
import type { UserProfile } from '../types';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredToken()));

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      return;
    }

    let cancelled = false;
    fetchCurrentUser()
      .then((profile) => {
        if (!cancelled) setUser(profile);
      })
      .catch(() => {
        if (!cancelled) {
          setStoredToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await loginAccount({ email, password });
    setStoredToken(response.access_token);
    setUser(response.user);
  }, []);

  const register = useCallback(async (email: string, fullName: string, password: string) => {
    const response = await registerAccount({
      email,
      full_name: fullName,
      password,
    });
    setStoredToken(response.access_token);
    setUser(response.user);
  }, []);

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, isLoading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
