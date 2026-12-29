import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { AUTH_REQUIRED } from '../utils/config';
import { setUnauthorizedHandler } from '../services/api';
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerOwner,
} from '../services/authService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(AUTH_REQUIRED);
  const [sessionExpired, setSessionExpired] = useState(false);

  const clearSession = useCallback((expired = false) => {
    setUser(null);
    setSessionExpired(expired);
  }, []);

  useEffect(() => {
    if (!AUTH_REQUIRED) return undefined;
    setUnauthorizedHandler(() => clearSession(true));
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  useEffect(() => {
    if (!AUTH_REQUIRED) {
      setLoading(false);
      return undefined;
    }

    let active = true;
    async function bootstrapSession() {
      try {
        const currentUser = await fetchCurrentUser();
        if (active) {
          setUser(currentUser);
          setSessionExpired(false);
        }
      } catch {
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }
    bootstrapSession();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (credentials) => {
    const data = await loginUser(credentials);
    setUser(data.user);
    setSessionExpired(false);
    return data.user;
  }, []);

  const register = useCallback(async (payload) => {
    const data = await registerOwner(payload);
    setUser(data.user);
    setSessionExpired(false);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      clearSession(false);
    }
  }, [clearSession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authRequired: AUTH_REQUIRED,
        isAuthenticated: Boolean(user),
        sessionExpired,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return context;
}
