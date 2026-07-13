import { useEffect, useState } from "react";
import "../styles/Profile.css";
import { useAuth } from "../context/AuthContext";

function Profile() {
  const { user, login } = useAuth();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ name: "", college: "", department: "", semester: "" });
  const [profileImageFile, setProfileImageFile] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const email = user?.email || window.localStorage.getItem("userEmail");
    if (!email) {
      setLoading(false);
      return;
    }

    (async () => {
      setLoading(true);
      try {
        const res = await fetch(`http://127.0.0.1:5000/api/profile/${encodeURIComponent(email)}`);
        const data = await res.json();
        if (res.ok && data.success) {
          setProfile(data.profile);
          setForm({
            name: data.profile.name || "",
            college: data.profile.college || "",
            department: data.profile.department || "",
            semester: data.profile.semester || "",
          });
        } else {
          setError(data.message || "Failed to load profile");
        }
      } catch (err) {
        setError("Network error while loading profile");
      } finally {
        setLoading(false);
      }
    })();
  }, [user]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((f) => ({ ...f, [name]: value }));
  };

  const handleProfileImageChange = (e) => {
    const file = e.target.files?.[0] || null;
    setProfileImageFile(file);
  };

  const handleSave = async () => {
    setMessage("");
    setError("");
    if (!form.name.trim()) return setError("Name is required");

    const formDataPayload = new FormData();
    formDataPayload.append("name", form.name.trim());
    formDataPayload.append("college", form.college.trim());
    formDataPayload.append("department", form.department.trim());
    formDataPayload.append("semester", form.semester.trim());
    if (profileImageFile) {
      formDataPayload.append("profile_image", profileImageFile);
    }

    try {
      const res = await fetch(`http://127.0.0.1:5000/api/profile/${encodeURIComponent(profile.email)}`, {
        method: "PUT",
        body: formDataPayload,
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setProfile(data.profile);
        setEditing(false);
        setMessage("Profile updated successfully");
        setProfileImageFile(null);
        login({ id: data.profile.id, name: data.profile.name, email: data.profile.email });
      } else {
        setError(data.message || "Failed to update profile");
      }
    } catch (err) {
      setError("Network error while updating profile");
    }
  };

  if (loading) return <div className="profile-page">Loading...</div>;

  if (!profile) return <div className="profile-page">No profile data available.</div>;

  const initials = (profile.name || "").split(" ").map((s) => s[0]).join("").slice(0, 2).toUpperCase();

  return (
    <div className="profile-page">
      <div className="profile-card">
<div className="profile-avatar">
            {profile.profile_image ? (
              <img src={`http://127.0.0.1:5000/uploads/${profile.profile_image}`} alt="avatar" />
            ) : profile.avatar_filename ? (
              <img src={`http://127.0.0.1:5000/uploads/${profile.avatar_filename}`} alt="avatar" />
            ) : (
              <div className="avatar-placeholder">{initials || "U"}</div>
            )}
          </div>

        <div className="profile-info">
          <h2>{profile.name}</h2>
          <p className="muted">{profile.email}</p>

          <div className="profile-meta">
            <p><strong>College:</strong> {profile.college || "Not set"}</p>
            <p><strong>Department:</strong> {profile.department || "Not set"}</p>
            <p><strong>Semester:</strong> {profile.semester || "Not set"}</p>
            <p><strong>Account Created:</strong> {profile.created_at}</p>
          </div>

          <div className="profile-stats">
            <div><strong>{profile.total_uploads}</strong><span>Total Uploaded Notes</span></div>
            <div><strong>{profile.total_downloads || 0}</strong><span>Total Downloads</span></div>
            <div><strong>{profile.total_views || 0}</strong><span>Total Views</span></div>
          </div>

          {!editing ? (
            <div className="profile-actions">
              <button className="btn" onClick={() => setEditing(true)}>Edit Profile</button>
            </div>
          ) : (
            <div className="profile-edit">
              {message && <p className="auth-success">{message}</p>}
              {error && <p className="auth-error">{error}</p>}
              <div className="form-row">
                <label>Profile photo</label>
                <input type="file" accept="image/*" onChange={handleProfileImageChange} />
              </div>
              <div className="form-row">
                <label>Full name</label>
                <input name="name" value={form.name} onChange={handleChange} />
              </div>
              <div className="form-row">
                <label>College</label>
                <input name="college" value={form.college} onChange={handleChange} />
              </div>
              <div className="form-row">
                <label>Department</label>
                <input name="department" value={form.department} onChange={handleChange} />
              </div>
              <div className="form-row">
                <label>Semester</label>
                <input name="semester" value={form.semester} onChange={handleChange} />
              </div>
              <div className="profile-actions">
                <button className="btn" onClick={handleSave}>Save Changes</button>
                <button className="btn btn--outline" onClick={() => { setEditing(false); setError(""); setMessage(""); }}>Cancel</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default Profile;