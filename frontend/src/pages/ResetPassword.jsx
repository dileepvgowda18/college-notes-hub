import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import "../styles/Auth.css";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000";

function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";
  const [formData, setFormData] = useState({ password: "", confirmPassword: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState("idle");
  const [message, setMessage] = useState("");

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormData((current) => ({ ...current, [name]: value }));
    setErrors((current) => ({ ...current, [name]: "", form: "" }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const nextErrors = {};
    if (!token) nextErrors.form = "Invalid reset link. Please request a new password reset link.";
    if (!formData.password) nextErrors.password = "Please enter a new password.";
    else if (formData.password.length < 8) nextErrors.password = "Password must be at least 8 characters.";
    if (!formData.confirmPassword) nextErrors.confirmPassword = "Please confirm your new password.";
    else if (formData.confirmPassword !== formData.password) nextErrors.confirmPassword = "Passwords do not match.";
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length || status === "loading") return;

    setStatus("loading");
    setMessage("");
    try {
      const response = await fetch(`${API_BASE}/api/reset-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, password: formData.password }),
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        setErrors({ form: data.code === "expired" ? "Reset link expired. Please request a new one." : data.code === "invalid" ? "Invalid reset link. Please request a new password reset link." : data.message || "Unable to reset password." });
        setStatus("idle");
        return;
      }
      setStatus("success");
      setMessage("Your password has been updated. You can now log in with your new password.");
    } catch {
      setErrors({ form: "Unable to reset password. Please try again." });
      setStatus("idle");
    }
  };

  if (status === "success") {
    return <div className="auth-page"><div className="auth-card auth-card--success"><div className="auth-header"><span className="auth-badge">All set</span><h1>Password reset successful</h1><p>{message}</p></div><Link className="auth-button auth-button--link" to="/login">Back to Login</Link></div></div>;
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <span className="auth-badge">Password reset</span>
          <h1>Reset your password</h1>
          <p>Choose a new password for your College Notes Hub account.</p>
        </div>
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {errors.form && <p className="auth-error" role="alert">{errors.form}</p>}
          <div className="auth-field auth-password-field">
            <label className="auth-label" htmlFor="new-password">New password</label>
            <div className="auth-password-input"><input id="new-password" className="auth-input" name="password" type={showPassword ? "text" : "password"} placeholder="At least 8 characters" value={formData.password} onChange={handleChange} autoComplete="new-password" /><button type="button" className="auth-password-toggle" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? "Hide" : "Show"}</button></div>
            {errors.password && <span className="auth-error">{errors.password}</span>}
          </div>
          <div className="auth-field auth-password-field">
            <label className="auth-label" htmlFor="confirm-password">Confirm new password</label>
            <div className="auth-password-input"><input id="confirm-password" className="auth-input" name="confirmPassword" type={showConfirm ? "text" : "password"} placeholder="Re-enter your password" value={formData.confirmPassword} onChange={handleChange} autoComplete="new-password" /><button type="button" className="auth-password-toggle" onClick={() => setShowConfirm((visible) => !visible)} aria-label={showConfirm ? "Hide password confirmation" : "Show password confirmation"}>{showConfirm ? "Hide" : "Show"}</button></div>
            {errors.confirmPassword && <span className="auth-error">{errors.confirmPassword}</span>}
          </div>
          <button className="auth-button" type="submit" disabled={status === "loading"}>{status === "loading" ? "Resetting..." : "Reset Password"}</button>
        </form>
        <p className="auth-footer">Back to <Link className="auth-link" to="/login">Login</Link></p>
      </div>
    </div>
  );
}

export default ResetPassword;
