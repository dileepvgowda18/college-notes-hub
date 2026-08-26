import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import "./Navbar.css";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";

function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const closeMenu = () => setMenuOpen(false);

  const handleLogout = () => {
    logout();
    closeMenu();
    navigate("/");
  };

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
            <li>
              <NavLink to="/" end className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                Home
              </NavLink>
            </li>
            <li>
              <NavLink to="/notes" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                Notes
              </NavLink>
            </li>
            <li>
              <NavLink to="/trending" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                🔥 Trending
              </NavLink>
            </li>
            {user ? (
              <>
                <li>
                  <NavLink to="/upload" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    Upload
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/my-uploads" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    My Uploads
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/favorites" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    Favorites
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/question-papers" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    Question Papers
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/assignments" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    Assignments
                  </NavLink>
                </li>
                <li>
                  <NavLink to="/profile" className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}>
                    Profile
                  </NavLink>
                </li>
              </>
            ) : null}
          </ul>
        </nav>

        <div className="navbar-actions">
          <button
            type="button"
            className="theme-toggle"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          >
            <span aria-hidden="true">{theme === "dark" ? "☀️" : "🌙"}</span>
            <span>{theme === "dark" ? "Light" : "Dark"}</span>
          </button>
          {!user ? (
            <>
              <NavLink to="/login" className="navbar-btn navbar-btn--outline" onClick={closeMenu}>
                Login
              </NavLink>
              <NavLink to="/register" className="navbar-btn navbar-btn--primary" onClick={closeMenu}>
                Register
              </NavLink>
            </>
          ) : (
            <>
              <button className="navbar-btn navbar-btn--outline" onClick={handleLogout}>
                Logout
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

export default Navbar;