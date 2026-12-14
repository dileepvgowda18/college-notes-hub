import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import { supabase } from "../lib/supabase";
import "../styles/Auth.css";

const bootstrapStateKey = Symbol.for("college-notes-hub.bootstrap-state");
const bootstrapState =
  globalThis[bootstrapStateKey] ||
  (globalThis[bootstrapStateKey] = {
    inFlight: new Map(),
    completed: new Set(),
  });

function requestBootstrap(user, profile) {
  if (!user?.id) {
    return Promise.reject(new Error("A Supabase user is required for account setup."));
  }

  if (bootstrapState.completed.has(user.id)) {
    return Promise.resolve({
      status: 200,
      ok: true,
      result: { success: true, already_bootstrapped: true },
    });
  }

  const existingRequest = bootstrapState.inFlight.get(user.id);
  if (existingRequest) return existingRequest;

  let request;
  request = (async () => {
    try {
      const response = await apiFetch("/api/auth/bootstrap", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile),
      });
      const result = await response.json();

      if (response.ok && result.success) {
        bootstrapState.completed.add(user.id);
      }

      return { status: response.status, ok: response.ok, result };
    } finally {
      if (bootstrapState.inFlight.get(user.id) === request) {
        bootstrapState.inFlight.delete(user.id);
      }
    }
  })();

  bootstrapState.inFlight.set(user.id, request);
  return request;
}

function markBootstrapComplete(userId) {
  if (userId) bootstrapState.completed.add(userId);
}

function getBootstrapProfile(user) {
  const metadata = user?.user_metadata || {};
  const name = metadata.name ?? metadata.full_name;

  return {
    name: typeof name === "string" ? name.trim() : "",
    college: typeof metadata.college === "string" ? metadata.college.trim() : "",
    department: typeof metadata.department === "string" ? metadata.department.trim() : "",
    semester: typeof metadata.semester === "string" ? metadata.semester.trim() : "",
  };
}

function validateBootstrapProfile(profile) {
  if (!profile.name) return "Full name is required to complete account setup.";
  if (profile.name.length > 200) return "Full name must be 200 characters or fewer.";
  if (!profile.college) return "College name is required to complete account setup.";
  if (profile.college.length > 200) return "College name must be 200 characters or fewer.";
  if (!profile.department) return "Department is required to complete account setup.";
  if (profile.department.length > 120) return "Department must be 120 characters or fewer.";
  if (!profile.semester) return "Semester is required to complete account setup.";
  if (profile.semester.length > 32) return "Semester must be 32 characters or fewer.";
  return "";
}

function hasConfirmedEmail(user) {
  return Boolean(user?.email_confirmed_at);
}

async function submitLegacyLink(password) {
  const { data, error } = await supabase.auth.getSession();
  if (error) throw error;

  const session = data.session;
  if (!session?.user?.email) {
    return { status: 0, message: "Sign in to Supabase before linking an account." };
  }
  if (!hasConfirmedEmail(session.user)) {
    return {
      status: 401,
      message: "Confirm your Supabase email before linking your existing account.",
    };
  }

  const response = await apiFetch("/api/auth/link-legacy", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      legacy_email: session.user.email,
      password,
    }),
  });
  const result = await response.json();
  return { status: response.status, ok: response.ok, result, userId: session.user.id };
}

function getSignInErrorMessage(error) {
  const code = error?.code?.toLowerCase();
  const message = error?.message?.toLowerCase() || "";

  if (
    code === "email_not_confirmed" ||
    message.includes("email not confirmed") ||
    message.includes("email is not confirmed")
  ) {
    return "Please verify your email address before logging in. Check your inbox for the confirmation link.";
  }

  if (
    code === "invalid_credentials" ||
    message.includes("invalid login credentials")
  ) {
    return "Invalid email or password.";
  }

  return "Unable to log in. Please try again.";
}

function Login() {
  const [formData, setFormData] = useState({
    email: "",
    password: "",
    remember: false,
  });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [needsBootstrapRetry, setNeedsBootstrapRetry] = useState(false);
  const [needsLegacyLink, setNeedsLegacyLink] = useState(false);
  const [legacyPassword, setLegacyPassword] = useState("");
  const navigate = useNavigate();
  const { login } = useAuth();
  const lifecycleRef = useRef(0);

  useEffect(() => {
    const lifecycle = lifecycleRef.current + 1;
    lifecycleRef.current = lifecycle;

    return () => {
      if (lifecycleRef.current === lifecycle) {
        lifecycleRef.current += 1;
      }
    };
  }, []);

  const finishBootstrap = useCallback(async (user, profile, isActive) => {
    const response = await requestBootstrap(user, profile);
    if (!isActive()) return "unmounted";

    if (response.status === 409) {
      setNeedsBootstrapRetry(false);
      setNeedsLegacyLink(true);
      setErrors({
        form: "Account setup could not be completed because this email is associated with an existing or conflicting account. If you believe it is a legacy account, you may try linking it below.",
      });
      return "conflict";
    }

    if (response.status === 401) {
      setNeedsBootstrapRetry(true);
      setErrors({
        form: "Please confirm your Supabase email before completing account setup. You can retry after confirmation.",
      });
      return "retry";
    }

    if (!response.ok || !response.result?.success) {
      setNeedsBootstrapRetry(true);
      setErrors({
        form: response.result?.message || "Unable to complete account setup.",
      });
      return "failed";
    }

    markBootstrapComplete(user.id);
    setNeedsBootstrapRetry(false);
    setNeedsLegacyLink(false);
    setLegacyPassword("");
    setErrors({});
    return "complete";
  }, []);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value,
    }));

    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrors({});
    setMessage("");
    setNeedsBootstrapRetry(false);
    setNeedsLegacyLink(false);

    const nextErrors = {};

    if (!formData.email.trim()) {
      nextErrors.email = "Email address is required.";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!formData.password.trim()) {
      nextErrors.password = "Password is required.";
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    const lifecycle = lifecycleRef.current;
    const isActive = () => lifecycleRef.current === lifecycle;
    let supabaseSignedIn = false;

    try {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: formData.email.trim().toLowerCase(),
        password: formData.password,
      });

      if (!isActive()) return;

      if (error) {
        setErrors((prev) => ({
          ...prev,
          form: getSignInErrorMessage(error),
        }));
        return;
      }

      if (!data.session) {
        setErrors((prev) => ({
          ...prev,
          form: "Unable to establish a login session. Please try again.",
        }));
        return;
      }

      supabaseSignedIn = true;
      const synchronized = await login();
      if (!isActive()) return;

      if (!synchronized) {
        setErrors((prev) => ({
          ...prev,
          form: "Your session could not be synchronized. Please try signing in again.",
        }));
        return;
      }

      const { data: sessionData, error: sessionError } =
        await supabase.auth.getSession();
      if (!isActive()) return;
      if (sessionError) throw sessionError;

      const session = sessionData.session || data.session;
      if (!session) {
        setErrors({
          form: "Your session could not be restored. Please sign in again.",
        });
        return;
      }

      const profile = getBootstrapProfile(session.user);
      const profileError = validateBootstrapProfile(profile);
      if (profileError) {
        if (hasConfirmedEmail(session.user)) {
          setNeedsLegacyLink(true);
          setErrors({
            form: "Account setup needs profile details that are not available in this Supabase account. If this is a legacy account, you may try linking it below.",
          });
        } else {
          setNeedsBootstrapRetry(true);
          setErrors({
            form: "Please confirm your Supabase email before completing account setup or linking a legacy account.",
          });
        }
        return;
      }

      const setupResult = await finishBootstrap(session.user, profile, isActive);
      if (setupResult === "complete" && isActive()) {
        setMessage("Login successful.");
        navigate("/");
      }
    } catch {
      if (isActive()) {
        if (supabaseSignedIn) {
          setNeedsBootstrapRetry(true);
          setErrors({
            form: "Sign-in succeeded, but backend account setup failed. Retry setup without signing in again.",
          });
        } else {
          setErrors({ form: "Network error. Please try again." });
        }
      }
    } finally {
      if (isActive()) setLoading(false);
    }
  };

  const handleRetryBootstrap = async () => {
    setLoading(true);
    setErrors({});
    const lifecycle = lifecycleRef.current;
    const isActive = () => lifecycleRef.current === lifecycle;

    try {
      const { data, error } = await supabase.auth.getSession();
      if (error) throw error;
      if (!data.session) {
        throw new Error("Sign in to Supabase before retrying account setup.");
      }

      const profile = getBootstrapProfile(data.session.user);
      const profileError = validateBootstrapProfile(profile);
      if (profileError) throw new Error(profileError);

      const setupResult = await finishBootstrap(data.session.user, profile, isActive);
      if (setupResult === "complete" && isActive()) {
        navigate("/");
      }
    } catch (error) {
      if (isActive()) {
        setNeedsBootstrapRetry(true);
        setErrors({ form: error.message || "Unable to retry account setup." });
      }
    } finally {
      if (isActive()) setLoading(false);
    }
  };

  const handleLegacyLink = async () => {
    if (!legacyPassword) {
      setErrors({ form: "Enter the password for your existing account." });
      return;
    }

    setLoading(true);
    setErrors({});
    const lifecycle = lifecycleRef.current;
    const isActive = () => lifecycleRef.current === lifecycle;

    try {
      const result = await submitLegacyLink(legacyPassword);
      if (!isActive()) return;

      if (!result.ok) {
        const backendMessage = result.result?.message || result.message;
        const errorMessage =
          result.status === 401
            ? backendMessage === "Confirm your Supabase email before linking your existing account."
              ? backendMessage
              : backendMessage === "Authentication required" ||
                  backendMessage === "Invalid authentication"
                ? "Your session has expired. Sign in again and retry account linking."
                : "We couldn't verify the legacy account. Confirm your Supabase email and check that the existing account uses the same email and password."
            : result.status === 503
              ? "Account linking is temporarily unavailable. Please try again later."
              : result.status === 500
                ? "We couldn't complete account linking due to a server issue. Please try again later."
            : result.status === 409
              ? "The backend could not link this account. The conflict may not be linkable; verify the account details or contact support."
              : result.status === 429
                ? "Too many linking attempts. Please try again later."
                : result.status === 400
                  ? "Check the existing account details and try again."
                  : "Unable to link the account. Please try again.";
        setErrors({ form: errorMessage });
        return;
      }

      markBootstrapComplete(result.userId);
      setNeedsLegacyLink(false);
      setNeedsBootstrapRetry(false);
      setLegacyPassword("");
      setMessage("Existing account linked successfully.");
      navigate("/");
    } catch {
      if (isActive()) {
        setErrors({ form: "Unable to link the account. Please try again." });
      }
    } finally {
      if (isActive()) setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <span className="auth-badge">Student Portal</span>
          <h1>Welcome back</h1>
          <p>Sign in to continue discovering notes, assignments, and study resources.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {message && <p className="auth-success">{message}</p>}
          {errors.form && <p className="auth-error">{errors.form}</p>}
          <div className="auth-field">
            <label className="auth-label" htmlFor="email">Email address</label>
            <input
              id="email"
              className="auth-input"
              name="email"
              type="email"
              placeholder="Enter your email address"
              value={formData.email}
              onChange={handleChange}
            />
            {errors.email && <span className="auth-error">{errors.email}</span>}
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="password">Password</label>
            <input
              id="password"
              className="auth-input"
              name="password"
              type="password"
              placeholder="Enter your password"
              value={formData.password}
              onChange={handleChange}
            />
            {errors.password && <span className="auth-error">{errors.password}</span>}
          </div>

          <div className="auth-checkbox-row">
            <label className="auth-checkbox">
              <input
                name="remember"
                type="checkbox"
                checked={formData.remember}
                onChange={handleChange}
              />
              <span>Remember me</span>
            </label>
            <Link className="auth-link" to="/forgot-password">
              Forgot password?
            </Link>
          </div>

          <button className="auth-button" type="submit" disabled={loading}>
            {loading ? "Logging in..." : "Login"}
          </button>
        </form>

        <p className="auth-footer">
          New here? <Link className="auth-link" to="/register">Create an account</Link>
        </p>

        {needsBootstrapRetry && (
          <button
            className="auth-button"
            type="button"
            onClick={handleRetryBootstrap}
            disabled={loading}
          >
            {loading ? "Retrying setup..." : "Retry account setup"}
          </button>
        )}

        {needsLegacyLink && (
          <div className="auth-form">
            <p className="auth-footer">
              This conflict may be an existing legacy account. Linking is only
              available after your Supabase email is confirmed.
            </p>
            <div className="auth-field">
              <label className="auth-label" htmlFor="legacyPassword">
                Existing account password
              </label>
              <input
                id="legacyPassword"
                className="auth-input"
                name="legacyPassword"
                type="password"
                value={legacyPassword}
                onChange={(e) => setLegacyPassword(e.target.value)}
                autoComplete="current-password"
              />
            </div>
            <button
              className="auth-button"
              type="button"
              onClick={handleLegacyLink}
              disabled={loading}
            >
              {loading ? "Linking account..." : "Try linking legacy account"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default Login;
