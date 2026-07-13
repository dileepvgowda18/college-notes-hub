import { useState } from "react";
import { NavLink } from "react-router-dom";
import "./Navbar.css";

const navigationItems = [
  { label: "Home", to: "/" },
  { label: "Notes", to: "/notes" },
  { label: "My Uploads", to: "/my-uploads" },
  { label: "Assignments", to: "/assignments" },
  { label: "Question Papers", to: "/question-papers" },
  { label: "Upload", to: "/upload" },
];

function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);

  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="navbar">
      <NavLink to="/" className="navbar-logo" onClick={closeMenu}>
        <span className="navbar-logo-icon" aria-hidden="true">
          📚
        </span>
        <span className="navbar-logo-text">College Notes Hub</span>
      </NavLink>

      <button
        type="button"
        className={`hamburger ${menuOpen ? "active" : ""}`}
        onClick={() => setMenuOpen((prev) => !prev)}
        aria-label="Toggle navigation menu"
        aria-expanded={menuOpen}
      >
        <span className="hamburger-line"></span>
        <span className="hamburger-line"></span>
        <span className="hamburger-line"></span>
      </button>

      <div className={`navbar-menu ${menuOpen ? "active" : ""}`}>
        <nav className="navbar-nav" aria-label="Primary navigation">
          <ul className="navbar-links">
            {navigationItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `navbar-link${isActive ? " active" : ""}`
                  }
                  onClick={closeMenu}
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="navbar-actions">
          <NavLink
            to="/login"
            className="navbar-btn navbar-btn--outline"
            onClick={closeMenu}
          >
            Login
          </NavLink>
          <NavLink
            to="/register"
            className="navbar-btn navbar-btn--primary"
            onClick={closeMenu}
          >
            Register
          </NavLink>
        </div>
      </div>
    </header>
  );
}

export default Navbar;