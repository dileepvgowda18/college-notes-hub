import { useState } from "react";
import { Link } from "react-router-dom";
import "../styles/Auth.css";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState("idle");
  const [message, setMessage] = useState("");
  const [developmentLink, setDevelopmentLink] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail) {
      setError("Please enter your email address.");
      return;
    }
    if (!/^\S+@\S+\.\S+$/.test(normalizedEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (status === "loading") return;

    setError("");
    setMessage("");
    setDevelopmentLink("");
    setStatus("loading");
    try {
      const response = await fetch(`${API_BASE}/api/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: normalizedEmail }),
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        setError(data.message || "Unable to send reset link. Please try again.");
        setStatus("idle");
        return;
      }
      setMessage(data.message || "If an account exists for this email, a password reset link has been sent.");
      setDevelopmentLink(data.development_reset_url || "");
      setStatus("success");
    } catch {
      setError("Unable to send reset link. Please try again.");
      setStatus("idle");
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <span className="auth-badge">Password reset</span>
          <h1>Forgot your password?</h1>
          <p>Enter your email address and we'll send you a link to reset your password.</p>
        </div>
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <div className="auth-field">
            <label className="auth-label" htmlFor="reset-email">Email address</label>
            <input id="reset-email" className="auth-input" name="email" type="email" placeholder="Enter your email" value={email} onChange={(event) => { setEmail(event.target.value); setError(""); }} autoComplete="email" />
            {error && <span className="auth-error" role="alert">{error}</span>}
          </div>
          {message && <p className="auth-success" role="status">{message}</p>}
          {developmentLink && <p className="auth-dev-link">Development mode: <a href={developmentLink}>Open reset link</a></p>}
          <button className="auth-button" type="submit" disabled={status === "loading"}>{status === "loading" ? "Sending..." : "Send Reset Link"}</button>
        </form>
        <p className="auth-footer">Back to <Link className="auth-link" to="/login">Login</Link></p>
      </div>
    </div>
  );
}

export default ForgotPassword;
