import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { auth, getApiErrorMessage, setCsrfToken, users } from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);

  const clearSession = useCallback(() => {
    setCsrfToken('');
    setUser(null);
  }, []);

  useEffect(() => {
    let active = true;
    const initializeSession = async () => {
      try {
        const response = await auth.me();
        if (active) {
          const { csrf_token: token, ...userData } = response.data;
          setCsrfToken(token);
          setUser(userData);
          setAuthError(null);
        }
      } catch (error) {
        if (active && error.response?.status !== 401) {
          setAuthError(getApiErrorMessage(error, 'Unable to verify your sign-in session.'));
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    const handleExpiredSession = () => clearSession();
    window.addEventListener('bearly:session-expired', handleExpiredSession);
    initializeSession();
    return () => {
      active = false;
      window.removeEventListener('bearly:session-expired', handleExpiredSession);
    };
  }, [clearSession]);

  const login = async (email, password, rememberMe = false) => {
    try {
      const response = await auth.login({ email, password, remember_me: rememberMe });
      const { csrf_token: token, ...userData } = response.data;
      setCsrfToken(token);
      setUser(userData);
      setAuthError(null);
      return userData;
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Sign-in failed.'));
    }
  };

  const register = async (userData) => {
    try {
      const response = await auth.register(userData);
      const { csrf_token: token, ...newUser } = response.data;
      setCsrfToken(token);
      setUser(newUser);
      setAuthError(null);
      return newUser;
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Account creation failed.'));
    }
  };

  const logout = async () => {
    try {
      await auth.logout();
      clearSession();
      setAuthError(null);
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Unable to sign out. Please try again.'));
    }
  };

  const logoutAll = async () => {
    try {
      await auth.logoutAll();
      clearSession();
      setAuthError(null);
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Unable to sign out all sessions.'));
    }
  };

  const changePassword = async (body) => {
    try {
      const response = await auth.changePassword(body);
      clearSession();
      return response.data;
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Unable to change password.'));
    }
  };

  const updateAccount = async (body) => {
    try {
      const response = await users.updateMe(body);
      setUser((current) => ({ ...current, ...response.data }));
      return response.data;
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Unable to update your account.'));
    }
  };

  const requestDeletion = async () => {
    try {
      return (await users.requestDeletion()).data;
    } catch (error) {
      throw new Error(getApiErrorMessage(error, 'Unable to record the deletion request.'));
    }
  };

  const value = {
    user,
    login,
    register,
    logout,
    logoutAll,
    changePassword,
    updateAccount,
    requestDeletion,
    loading,
    authError,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within an AuthProvider');
  return context;
};

export default AuthContext;
