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

  const links = [
    ["/", "🏠", "Home", true],
    ["/notes", "📚", "Notes"],
    ["/trending", "🔥", "Trending"],
    ...(user ? [
      ["/upload", "⬆", "Upload"],
      ["/my-uploads", "📤", "My Uploads"],
      ["/favorites", "❤️", "Favorites"],
      ["/question-papers", "📄", "Question Papers"],
      ["/assignments", "📝", "Assignments"],
      ["/profile", "👤", "Profile"],
    ] : []),
  ];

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

      <div className="navbar-header-actions">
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
          {user ? <NavLink to="/profile" className="navbar-profile" onClick={closeMenu}>👤 <span>Profile</span></NavLink> : <NavLink to="/login" className="navbar-profile" onClick={closeMenu}>Login</NavLink>}
      </div>
      <aside className={`app-sidebar${menuOpen ? " open" : ""}`}>
        <nav aria-label="Primary navigation">
          <p className="sidebar-label">Workspace</p>
          <ul className="navbar-links">
            {links.map(([path, icon, label, isHome]) => (
              <li key={path}><NavLink to={path} end={isHome} className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`} onClick={closeMenu}><span aria-hidden="true">{icon}</span><span>{label}</span></NavLink></li>
            ))}
          </ul>
        </nav>
        <div className="sidebar-footer">
          {!user && <div className="sidebar-auth"><NavLink to="/register" className="navbar-btn navbar-btn--primary" onClick={closeMenu}>Register</NavLink></div>}
          {user && <button type="button" className="navbar-link sidebar-logout" onClick={handleLogout}>🚪 <span>Logout</span></button>}
        </div>
      </aside>
    </header>
  );
}

export default Navbar;