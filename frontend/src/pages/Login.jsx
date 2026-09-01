import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import "../styles/Auth.css";

function Login() {
  const [formData, setFormData] = useState({
    email: "",
    password: "",
    remember: false,
  });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const navigate = useNavigate();
  const { login } = useAuth();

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

  const handleSubmit = (e) => {
    e.preventDefault();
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

    if (Object.keys(nextErrors).length === 0) {
      // perform login against backend
      (async () => {
        setLoading(true);
        setMessage("");
        try {
          const res = await fetch(`${import.meta.env.VITE_API_BASE_URL}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: formData.email.trim().toLowerCase(), password: formData.password }),
          });
          const data = await res.json();
          if (res.ok && data.success) {
            const user = { id: data.id, name: data.name, email: data.email };
            login(user);
            setMessage("Login successful.");
            navigate("/");
          } else {
            setErrors((prev) => ({ ...prev, form: data.message || "Login failed" }));
          }
        } catch (err) {
          setErrors((prev) => ({ ...prev, form: "Network error. Please try again." }));
        } finally {
          setLoading(false);
        }
      })();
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
              <input name="remember" type="checkbox" checked={formData.remember} onChange={handleChange} />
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
      </div>
    </div>
  );
}

export default Login;
