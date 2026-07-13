import { useState } from "react";
import { Link } from "react-router-dom";
import "../styles/Auth.css";

function ForgotPassword() {
  const [formData, setFormData] = useState({
    email: "",
    otp: "",
    password: "",
    confirmPassword: "",
  });
  const [showOtp, setShowOtp] = useState(false);
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));

    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
  };

  const handleSendOtp = (e) => {
    e.preventDefault();
    const nextErrors = {};

    if (!formData.email.trim()) {
      nextErrors.email = "Email address is required.";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length === 0) {
      setShowOtp(true);
      setMessage("A verification code has been sent to your email.");
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const nextErrors = {};

    if (!formData.email.trim()) {
      nextErrors.email = "Email address is required.";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!showOtp || !formData.otp.trim()) {
      nextErrors.otp = "OTP is required.";
    }

    if (!formData.password.trim()) {
      nextErrors.password = "New password is required.";
    } else if (formData.password.length < 8) {
      nextErrors.password = "Password must be at least 8 characters.";
    }

    if (formData.confirmPassword !== formData.password) {
      nextErrors.confirmPassword = "Passwords do not match.";
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length === 0) {
      setMessage("Your password has been reset successfully.");
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <span className="auth-badge">Password reset</span>
          <h1>Reset your password</h1>
          <p>Enter your email, verify your identity, and choose a new password.</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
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

          <button className="auth-button auth-button--secondary" type="button" onClick={handleSendOtp}>
            Send OTP
          </button>

          {showOtp && (
            <>
              <div className="auth-field">
                <label className="auth-label" htmlFor="otp">OTP</label>
                <input
                  id="otp"
                  className="auth-input"
                  name="otp"
                  type="text"
                  placeholder="Enter the 6-digit OTP"
                  value={formData.otp}
                  onChange={handleChange}
                />
                {errors.otp && <span className="auth-error">{errors.otp}</span>}
              </div>

              <div className="auth-field">
                <label className="auth-label" htmlFor="password">New password</label>
                <input
                  id="password"
                  className="auth-input"
                  name="password"
                  type="password"
                  placeholder="Create a new password"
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
                  placeholder="Re-enter your new password"
                  value={formData.confirmPassword}
                  onChange={handleChange}
                />
                {errors.confirmPassword && <span className="auth-error">{errors.confirmPassword}</span>}
              </div>
            </>
          )}

          {message && <p className="auth-success">{message}</p>}

          <button className="auth-button" type="submit">
            Reset Password
          </button>
        </form>

        <p className="auth-footer">
          Back to <Link className="auth-link" to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}

export default ForgotPassword;
