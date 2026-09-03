import { useCallback, useEffect, useState } from "react";
import "../styles/Profile.css";
import { useAuth } from "../context/AuthContext";

const API_BASE = import.meta.env.VITE_API_BASE_URL;

const DEPARTMENTS = [
  "Computer Science",
  "Information Science",
  "Electronics",
  "Mechanical",
  "Civil",
  "MBA",
];

function formatDate(dateString) {
  if (!dateString) return "Not provided";
  const date = new Date(dateString.replace(" ", "T"));
  if (Number.isNaN(date.getTime())) return dateString;
  return date.toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function getInitials(name) {
  return (name || "")
    .split(" ")
    .filter(Boolean)
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase() || "U";
}

function UploadIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M12 16V4m0 0l-4 4m4-4l4 4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" strokeLinecap="round" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M12 4v12m0 0l-4-4m4 4l4-4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M4 20h16" strokeLinecap="round" />
    </svg>
  );
}

function ViewIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function DocumentIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M6 3h8l4 4v14H6z" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M14 3v5h5M9 13h6M9 17h6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function ProfileEditModal({ form, error, saving, onChange, onSave, onClose, closing }) {
  return (
    <div className={`profile-modal-overlay${closing ? " profile-modal-overlay--closing" : ""}`} onClick={onClose}>
      <div
        className={`profile-modal${closing ? " profile-modal--closing" : ""}`}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="profile-modal-title"
      >
        <header className="profile-modal__header">
          <div>
            <p className="profile-modal__eyebrow">Student Profile</p>
            <h2 id="profile-modal-title">Edit Profile</h2>
          </div>
          <button type="button" className="profile-modal__close" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </header>

        <form
          className="profile-modal__form"
          onSubmit={(e) => {
            e.preventDefault();
            onSave();
          }}
        >
          {error && <p className="profile-modal__error">{error}</p>}

          <div className="profile-modal__field">
            <label htmlFor="modal-college">College</label>
            <input
              id="modal-college"
              name="college"
              value={form.college}
              onChange={onChange}
              placeholder="Enter your college name"
            />
          </div>

          <div className="profile-modal__field">
            <label htmlFor="modal-department">Department</label>
            <select id="modal-department" name="department" value={form.department} onChange={onChange}>
              <option value="">Select department</option>
              {DEPARTMENTS.map((dept) => (
                <option key={dept} value={dept}>{dept}</option>
              ))}
            </select>
          </div>

          <div className="profile-modal__field">
            <label htmlFor="modal-semester">Semester</label>
            <select id="modal-semester" name="semester" value={form.semester} onChange={onChange}>
              <option value="">Select semester</option>
              {Array.from({ length: 8 }, (_, index) => (
                <option key={index + 1} value={String(index + 1)}>{index + 1}</option>
              ))}
            </select>
          </div>

          <div className="profile-modal__actions">
            <button type="button" className="profile-btn profile-btn--ghost" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="profile-btn profile-btn--primary" disabled={saving}>
              {saving ? "Saving..." : "Save"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function Profile() {
  const { user } = useAuth();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalClosing, setModalClosing] = useState(false);
  const [form, setForm] = useState({ college: "", department: "", semester: "" });
  const [saving, setSaving] = useState(false);
  const [modalError, setModalError] = useState("");
  const [toast, setToast] = useState("");

  const getUserEmail = useCallback(() => {
    return user?.email || window.localStorage.getItem("userEmail");
  }, [user]);

  const fetchProfile = useCallback(async () => {
    const email = getUserEmail();
    if (!email) {
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/profile?email=${encodeURIComponent(email)}`);
      const data = await res.json();
      if (res.ok && data.success) {
        setProfile(data.profile);
        setForm({
          college: data.profile.college || "",
          department: data.profile.department || "",
          semester: data.profile.semester || "",
        });
      } else {
        console.error("Profile API error:", {
          status: res.status,
          data,
          email
        });
      }
    } catch (err) {
      console.error("Failed to fetch profile:", err);
    } finally {
      setLoading(false);
    }
  }, [getUserEmail]);

  useEffect(() => {
    fetchProfile();
  }, [fetchProfile]);

  useEffect(() => {
    const handleDownloadUpdate = () => {
      fetchProfile();
    };

    window.addEventListener("download-count-updated", handleDownloadUpdate);
    return () => window.removeEventListener("download-count-updated", handleDownloadUpdate);
  }, [fetchProfile]);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = window.setTimeout(() => setToast(""), 4000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!modalOpen) return undefined;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [modalOpen]);

  const isProfileIncomplete = (profileData) => {
    if (!profileData) return true;
    return !profileData.college || !profileData.department || !profileData.semester;
  };

  const openModal = () => {
    setModalError("");
    setForm({
      college: profile?.college || "",
      department: profile?.department || "",
      semester: profile?.semester || "",
    });
    setModalClosing(false);
    setModalOpen(true);
  };

  const closeModal = () => {
    setModalClosing(true);
    window.setTimeout(() => {
      setModalOpen(false);
      setModalClosing(false);
      setModalError("");
      setForm({
        college: profile?.college || "",
        department: profile?.department || "",
        semester: profile?.semester || "",
      });
    }, 220);
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((f) => ({ ...f, [name]: value }));
  };

  const handleSave = async () => {
    setModalError("");

    if (!form.college.trim() || !form.department || !form.semester) {
      setModalError("College, department and semester are required");
      return;
    }

    const email = getUserEmail();
    if (!email) {
      setModalError("No user email found");
      return;
    }

    setSaving(true);
    try {
      const res = await fetch(`${API_BASE}/api/profile?email=${encodeURIComponent(email)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          college: form.college.trim(),
          department: form.department,
          semester: form.semester,
        }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        closeModal();
        setToast("Profile updated successfully");
        await fetchProfile();
      } else {
        setModalError(data.message || "Failed to update profile");
      }
    } catch (err) {
      setModalError("Network error while updating profile");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="profile-page">
        <div className="profile-page__inner">
          <div className="profile-loading profile-loading--skeleton" aria-label="Loading profile">
            <div className="profile-skeleton profile-skeleton--avatar" />
            <div className="profile-skeleton profile-skeleton--title" />
            <div className="profile-skeleton profile-skeleton--line" />
            <div className="profile-skeleton profile-skeleton--line profile-skeleton--short" />
          </div>
        </div>
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="profile-page">
        <div className="profile-page__inner">
          <div className="profile-empty"><h2>Unable to load profile</h2><p>Please try again.</p><button type="button" className="profile-btn profile-btn--primary" onClick={fetchProfile}>Try Again</button></div>
        </div>
      </div>
    );
  }

  const profileIncomplete = isProfileIncomplete(profile);
  const initials = getInitials(profile.name);

  return (
    <div className="profile-page">
      {toast && (
        <div className="profile-toast" role="status">
          <span className="profile-toast__icon">✓</span>
          {toast}
        </div>
      )}

      <div className="profile-page__inner">
        <section className="profile-header-card">
          <div className="profile-header-card__main">
            <div className="profile-avatar">
              {profile.profile_image ? (
                <img
                  src={`${API_BASE}/uploads/${profile.profile_image}`}
                  alt={`${profile.name}'s avatar`}
                />
              ) : (
                <div className="profile-avatar__placeholder" aria-hidden="true">
                  {initials}
                </div>
              )}
            </div>

            <div className="profile-header-card__info">
              <p className="profile-header-card__label">Student Profile</p>
              <h1>{profile.name || "Student"}</h1>
              <p className="profile-header-card__email">{profile.email || "Not provided"}</p>
              <p className="profile-header-card__college">{profile.college || "Not provided"}</p>
              <p className="profile-header-card__meta">
                <span>Member since</span>
                <strong>{formatDate(profile.created_at)}</strong>
              </p>
            </div>
          </div>

          <button type="button" className="profile-btn profile-btn--primary" onClick={openModal}>
            {profileIncomplete ? "Complete Your Profile" : "Edit Profile"}
          </button>
        </section>

        {profileIncomplete && (
          <section className="profile-complete-card">
            <div className="profile-complete-card__icon" aria-hidden="true">!</div>
            <div>
              <h2>Complete Your Profile</h2>
              <p>Add your college, department, and semester to unlock the full student dashboard experience.</p>
            </div>
            <button type="button" className="profile-btn profile-btn--accent" onClick={openModal}>
              Complete Now
            </button>
          </section>
        )}

        <div className="profile-dashboard-grid">
          <section className="profile-info-card">
            <header className="profile-section-header">
              <h2>Student Information</h2>
              <p>Your academic details</p>
            </header>

            <dl className="profile-info-list">
              <div className="profile-info-list__item">
                <dt>College</dt>
                <dd>{profile.college || <span className="profile-muted">Not provided</span>}</dd>
              </div>
              <div className="profile-info-list__item">
                <dt>Department</dt>
                <dd>{profile.department || <span className="profile-muted">Not provided</span>}</dd>
              </div>
              <div className="profile-info-list__item">
                <dt>Semester</dt>
                <dd>{profile.semester || <span className="profile-muted">Not provided</span>}</dd>
              </div>
            </dl>
          </section>

          <section className="profile-stats-section">
            <header className="profile-section-header">
              <h2>Statistics</h2>
              <p>Your activity overview</p>
            </header>

            <div className="profile-stats-grid">
              <article className="profile-stat-card profile-stat-card--question-papers">
                <div className="profile-stat-card__icon">
                  <UploadIcon />
                </div>
                <div>
                  <p className="profile-stat-card__value">{profile.total_uploaded_notes}</p>
                  <p className="profile-stat-card__label">Total Uploaded Notes</p>
                </div>
              </article>

              <article className="profile-stat-card profile-stat-card--uploads">
                <div className="profile-stat-card__icon">
                  <DocumentIcon />
                </div>
                <div>
                  <p className="profile-stat-card__value">{profile.total_uploaded_question_papers ?? 0}</p>
                  <p className="profile-stat-card__label">Question Papers Uploaded</p>
                </div>
              </article>

              <article className="profile-stat-card profile-stat-card--assignments">
                <div className="profile-stat-card__icon">
                  <UploadIcon />
                </div>
                <div>
                  <p className="profile-stat-card__value">{profile.total_uploaded_assignments ?? 0}</p>
                  <p className="profile-stat-card__label">Assignments Uploaded</p>
                </div>
              </article>

              <article className="profile-stat-card profile-stat-card--downloads">
                <div className="profile-stat-card__icon">
                  <DownloadIcon />
                </div>
                <div>
                  <p className="profile-stat-card__value">{profile.total_downloads ?? 0}</p>
                  <p className="profile-stat-card__label">Total Downloads</p>
                </div>
              </article>

              <article className="profile-stat-card profile-stat-card--views">
                <div className="profile-stat-card__icon">
                  <ViewIcon />
                </div>
                <div>
                  <p className="profile-stat-card__value">{profile.total_views ?? 0}</p>
                  <p className="profile-stat-card__label">Total Views</p>
                </div>
              </article>
            </div>
          </section>
        </div>
      </div>

      {modalOpen && (
        <ProfileEditModal
          form={form}
          error={modalError}
          saving={saving}
          onChange={handleChange}
          onSave={handleSave}
          onClose={closeModal}
          closing={modalClosing}
        />
      )}
    </div>
  );
}

export default Profile;
