import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import { supabase } from "../lib/supabase";
import { validateName } from "../lib/validation";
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
  const nameValidation = validateName(profile.name);
  if (!nameValidation.valid) return nameValidation.error;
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

function Register() {
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    college: "",
    department: "",
    semester: "",
    password: "",
    confirmPassword: "",
  });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [needsBootstrapRetry, setNeedsBootstrapRetry] = useState(false);
  const [needsLegacyLink, setNeedsLegacyLink] = useState(false);
  const [legacyPassword, setLegacyPassword] = useState("");
  const { session, isInitialized } = useAuth();
  const lifecycleRef = useRef(0);
  const verificationReturn =
    new URLSearchParams(window.location.search).get("verified") === "1";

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
      setMessage(
        "Account setup could not be completed because this email is associated with an existing or conflicting account. If you believe it is a legacy account, you may try linking it below."
      );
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
    setMessage(
      response.result.already_bootstrapped
        ? "Your account setup is already complete."
        : "Account created successfully."
    );
    return "complete";
  }, []);

  useEffect(() => {
    if (!verificationReturn || !isInitialized) return undefined;

    let active = true;
    const isActive = () => active;

    if (!session) {
      setMessage("After confirming your email, sign in to complete account setup.");
      return () => {
        active = false;
      };
    }

    const profile = getBootstrapProfile(session.user);
    const profileError = validateBootstrapProfile(profile);
    if (profileError) {
      setErrors({ form: profileError });
      return () => {
        active = false;
      };
    }

    setLoading(true);
    finishBootstrap(session.user, profile, isActive)
      .catch((error) => {
        if (!isActive()) return;
        setNeedsBootstrapRetry(true);
        setErrors({ form: error.message || "Unable to complete account setup." });
      })
      .finally(() => {
        if (isActive()) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [finishBootstrap, isInitialized, session, verificationReturn]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));

    if (name === "name") {
      if (!value.trim()) {
        setErrors((prev) => (prev.name ? { ...prev, name: "" } : prev));
      } else {
        const result = validateName(value);
        setErrors((prev) => ({ ...prev, name: result.valid ? "" : result.error }));
      }
      return;
    }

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

    const nameValidation = validateName(formData.name);
    if (!nameValidation.valid) {
      nextErrors.name = nameValidation.error;
    }

    if (!formData.email.trim()) {
      nextErrors.email = "Email address is required.";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!formData.college.trim()) {
      nextErrors.college = "College name is required.";
    } else if (formData.college.trim().length > 200) {
      nextErrors.college = "College name must be 200 characters or fewer.";
    }

    if (!formData.department) {
      nextErrors.department = "Department is required.";
    } else if (formData.department.length > 120) {
      nextErrors.department = "Department must be 120 characters or fewer.";
    }

    if (!formData.semester) {
      nextErrors.semester = "Semester is required.";
    } else if (formData.semester.length > 32) {
      nextErrors.semester = "Semester must be 32 characters or fewer.";
    }

    if (!formData.password.trim()) {
      nextErrors.password = "Password is required.";
    } else if (formData.password.length < 8) {
      nextErrors.password = "Password must be at least 8 characters.";
    }

    if (formData.confirmPassword !== formData.password) {
      nextErrors.confirmPassword = "Passwords do not match.";
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) return;

    setLoading(true);
    const lifecycle = lifecycleRef.current;
    const isActive = () => lifecycleRef.current === lifecycle;
    const profile = {
      name: nameValidation.value,
      college: formData.college.trim(),
      department: formData.department,
      semester: formData.semester,
    };
    let hasSession = false;

    try {
      const { data, error } = await supabase.auth.signUp({
        email: formData.email.trim().toLowerCase(),
        password: formData.password,
        options: {
          data: profile,
          emailRedirectTo: `${window.location.origin}/register?verified=1`,
        },
      });

      if (!isActive()) return;

      if (error) {
        const alreadyExists =
          error.code === "user_already_exists" ||
          error.message?.toLowerCase().includes("already registered");
        setErrors({
          form: alreadyExists
            ? "An account may already exist for this email. Sign in or use the explicit account-linking flow; do not register another account."
            : error.message || "Registration failed.",
        });
        return;
      }

      if (!data.session) {
        setMessage(
          "Account created. Check your email to confirm it. After confirmation, sign in to complete backend account setup."
        );
        return;
      }

      hasSession = true;
      const profileError = validateBootstrapProfile(profile);
      if (profileError) {
        setErrors({ form: profileError });
        return;
      }

      await finishBootstrap(data.session.user, profile, isActive);
    } catch (error) {
      if (isActive()) {
        setNeedsBootstrapRetry(hasSession);
        setErrors({
          form: hasSession
            ? "Supabase signup succeeded, but backend account setup failed. Retry setup without signing up again."
            : error.message || "Registration failed. Please try again.",
        });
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

      await finishBootstrap(data.session.user, profile, isActive);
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
        const message =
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
        setErrors({ form: message });
        return;
      }

      markBootstrapComplete(result.userId);
      setNeedsLegacyLink(false);
      setNeedsBootstrapRetry(false);
      setLegacyPassword("");
      setMessage("Existing account linked successfully.");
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
          <span className="auth-badge">Create account</span>
          <h1>Create your account</h1>
          <p>Register with your personal email and complete your academic profile.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="auth-field">
            <label className="auth-label" htmlFor="name">Full name</label>
            <input
              id="name"
              className="auth-input"
              name="name"
              type="text"
              placeholder="Enter your full name"
              value={formData.name}
              maxLength={200}
              aria-invalid={Boolean(errors.name)}
              onChange={handleChange}
            />
            {errors.name && <span className="auth-error" role="alert">{errors.name}</span>}
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="email">Email address</label>
            <input
              id="email"
              className="auth-input"
              name="email"
              type="email"
              placeholder="Enter your personal email"
              value={formData.email}
              onChange={handleChange}
            />
            {errors.email && <span className="auth-error">{errors.email}</span>}
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="college">College name</label>
            <input
              id="college"
              className="auth-input"
              name="college"
              type="text"
              placeholder="Enter or search your college"
              value={formData.college}
              maxLength={200}
              onChange={handleChange}
            />
            {errors.college && <span className="auth-error">{errors.college}</span>}
          </div>

          <div className="auth-row">
            <div className="auth-field">
              <label className="auth-label" htmlFor="department">Department / Branch</label>
              <select id="department" className="auth-select" name="department" value={formData.department} onChange={handleChange}>
                <option value="">Select department</option>
                <option value="Computer Science">Computer Science</option>
                <option value="Information Science">Information Science</option>
                <option value="Electronics">Electronics</option>
                <option value="Mechanical">Mechanical</option>
                <option value="Civil">Civil</option>
                <option value="MBA">MBA</option>
              </select>
              {errors.department && <span className="auth-error">{errors.department}</span>}
            </div>

            <div className="auth-field">
              <label className="auth-label" htmlFor="semester">Semester</label>
              <select id="semester" className="auth-select" name="semester" value={formData.semester} onChange={handleChange}>
                <option value="">Select semester</option>
                {Array.from({ length: 8 }, (_, index) => (
                  <option key={index + 1} value={index + 1}>{index + 1}</option>
                ))}
              </select>
              {errors.semester && <span className="auth-error">{errors.semester}</span>}
            </div>
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="password">Create password</label>
            <input
              id="password"
              className="auth-input"
              name="password"
              type="password"
              placeholder="Create a password"
              value={formData.password}
              onChange={handleChange}
            />
            {errors.password && <span className="auth-error">{errors.password}</span>}
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="confirmPassword">Confirm password</label>
            <input
              id="confirmPassword"
              className="auth-input"
              name="confirmPassword"
              type="password"
              placeholder="Re-enter your password"
              value={formData.confirmPassword}
              onChange={handleChange}
            />
            {errors.confirmPassword && <span className="auth-error">{errors.confirmPassword}</span>}
          </div>

          {message && <p className="auth-success">{message}</p>}
          {errors.form && <p className="auth-error">{errors.form}</p>}

          <button className="auth-button" type="submit" disabled={loading}>
            {loading ? "Creating account..." : "Create Account"}
          </button>
        </form>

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

        <p className="auth-footer">
          Already have an account? <Link className="auth-link" to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}

export default Register;
