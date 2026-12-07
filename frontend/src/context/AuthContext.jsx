import React, {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { Navigate } from "react-router-dom";
import { supabase } from "../lib/supabase";

const AuthContext = createContext(null);

function getContextUser(session) {
  const authUser = session?.user;

  if (!authUser) return null;

  return {
    ...authUser,
    name:
      authUser.user_metadata?.name ??
      authUser.user_metadata?.full_name ??
      "",
  };
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [user, setUser] = useState(null);
  const [isInitialized, setIsInitialized] = useState(false);
  const [authError, setAuthError] = useState(null);
  const authEventVersion = useRef(0);

  useEffect(() => {
    let isMounted = true;

    const applySession = (nextSession) => {
      setSession(nextSession);
      setUser(getContextUser(nextSession));
    };

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      authEventVersion.current += 1;

      if (!isMounted) return;

      applySession(nextSession);
      setAuthError(null);
      setIsInitialized(true);
    });

    const versionBeforeSessionRead = authEventVersion.current;

    supabase.auth
      .getSession()
      .then(({ data, error }) => {
        if (!isMounted || authEventVersion.current !== versionBeforeSessionRead) {
          return;
        }

        if (error) {
          applySession(null);
          setAuthError(error);
        } else {
          applySession(data.session);
          setAuthError(null);
        }

        setIsInitialized(true);
      })
      .catch((error) => {
        if (!isMounted || authEventVersion.current !== versionBeforeSessionRead) {
          return;
        }

        applySession(null);
        setAuthError(error);
        setIsInitialized(true);
      });

    return () => {
      isMounted = false;
      subscription.unsubscribe();
    };
  }, []);

  // Compatibility shim: synchronizes from Supabase, never accepts a user object as proof.
  const login = async () => {
    try {
      const { data, error } = await supabase.auth.getSession();

      if (error) throw error;

      if (!data.session) {
        setAuthError(new Error("No active Supabase session."));
        return false;
      }

      setSession(data.session);
      setUser(getContextUser(data.session));
      setAuthError(null);
      setIsInitialized(true);
      return true;
    } catch (error) {
      setAuthError(error);
      return false;
    }
  };

  const logout = async () => {
    setAuthError(null);

    try {
      const { error } = await supabase.auth.signOut();

      if (error) throw error;

      setSession(null);
      setUser(null);

      try {
        window.localStorage.removeItem("user");
        window.localStorage.removeItem("userEmail");
      } catch (error) {
        setAuthError(error);
      }

      return true;
    } catch (error) {
      setAuthError(error);
      return false;
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, session, login, logout, isInitialized, authError }}
    >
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
