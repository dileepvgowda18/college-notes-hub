import { useState } from "react";
import { Link } from "react-router-dom";
import "../styles/Auth.css";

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

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));

    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: "" }));
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const nextErrors = {};

    if (!formData.name.trim()) {
      nextErrors.name = "Full name is required.";
    }

    if (!formData.email.trim()) {
      nextErrors.email = "Email address is required.";
    } else if (!/\S+@\S+\.\S+/.test(formData.email)) {
      nextErrors.email = "Enter a valid email address.";
    }

    if (!formData.college.trim()) {
      nextErrors.college = "College name is required.";
    }

    if (!formData.department) {
      nextErrors.department = "Department is required.";
    }

    if (!formData.semester) {
      nextErrors.semester = "Semester is required.";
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

    if (Object.keys(nextErrors).length === 0) {
      try {
        const resp = await fetch(`${import.meta.env.VITE_API_BASE_URL}/api/register`, {
  method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: formData.name.trim(),
            email: formData.email.trim(),
            college: formData.college.trim(),
            department: formData.department,
            semester: formData.semester,
            password: formData.password,
          }),
        });

        const result = await resp.json();
        if (!resp.ok || !result.success) {
          setMessage("");
          setErrors({ form: result.message || "Registration failed" });
          return;
        }

        window.localStorage.setItem("userEmail", formData.email.trim());
        setMessage(result.message || "Account created successfully.");
      } catch (err) {
        setErrors({ form: err.message || "Registration failed" });
      }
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
              onChange={handleChange}
            />
            {errors.name && <span className="auth-error">{errors.name}</span>}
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

          <button className="auth-button" type="submit">
            Create Account
          </button>
        </form>

        <p className="auth-footer">
          Already have an account? <Link className="auth-link" to="/login">Login</Link>
        </p>
      </div>
    </div>
  );
}

export default Register;
