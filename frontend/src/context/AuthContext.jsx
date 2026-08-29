import React, { createContext, useContext, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isInitialized, setIsInitialized] = useState(false);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem("user");
      if (raw) {
        setUser(JSON.parse(raw));
      }
    } catch (err) {
      window.localStorage.removeItem("user");
    } finally {
      setIsInitialized(true);
    }
  }, []);

  const login = (userObj) => {
    setUser(userObj);
    try {
      window.localStorage.setItem("user", JSON.stringify(userObj));
      window.localStorage.setItem("userEmail", userObj.email);
    } catch (err) {}
  };

  const logout = () => {
    setUser(null);
    try {
      window.localStorage.removeItem("user");
      window.localStorage.removeItem("userEmail");
    } catch (err) {}
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, isInitialized }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}

export function RequireAuth({ children }) {
  const { user, isInitialized } = useContext(AuthContext);
  if (!isInitialized) return null;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default AuthContext;
