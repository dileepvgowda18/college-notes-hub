import { useState } from "react";
import "../styles/Upload.css";

function Upload() {
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    college: "",
    department: "",
    semester: "",
    subject: "",
  });
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isUploading, setIsUploading] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    if (error) setError("");
    if (success) setSuccess("");
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];

    if (!selectedFile) {
      setFile(null);
      setError("");
      return;
    }

    if (selectedFile.type !== "application/pdf") {
      setFile(null);
      setError("Only PDF files are allowed.");
      return;
    }

    setFile(selectedFile);
    setError("");
    if (success) setSuccess("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (
      !formData.title.trim() ||
      !formData.description.trim() ||
      !formData.college ||
      !formData.department ||
      !formData.semester ||
      !formData.subject ||
      !file
    ) {
      setError("Please fill in all fields and upload a PDF file.");
      setSuccess("");
      return;
    }

    setError("");
    setSuccess("");
    setIsUploading(true);

    const uploadData = new FormData();
    uploadData.append("title", formData.title);
    uploadData.append("description", formData.description);
    uploadData.append("college", formData.college);
    uploadData.append("department", formData.department);
    uploadData.append("semester", formData.semester);
    uploadData.append("subject", formData.subject);
    uploadData.append("pdf", file);
    const userEmail = window.localStorage.getItem("userEmail");
    if (userEmail) {
      uploadData.append("uploader_email", userEmail);
    }

    try {
      const response = await fetch("http://127.0.0.1:5000/api/upload-note", {
        method: "POST",
        body: uploadData,
      });

      const result = await response.json();

      if (!response.ok || !result.success) {
        throw new Error(result.message || "Upload failed.");
      }

      setSuccess("Note uploaded successfully!");
      setFormData({
        title: "",
        description: "",
        college: "",
        department: "",
        semester: "",
        subject: "",
      });
      setFile(null);
      e.target.reset();
    } catch (err) {
      setError(err.message || "Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="upload-page">
      <div className="upload-card">
        <div className="upload-header">
          <span className="upload-badge">Share knowledge</span>
          <h1>Upload Notes</h1>
          <p>Upload your study material for others in your college community.</p>
        </div>

        <form className="upload-form" onSubmit={handleSubmit}>
          <div className="upload-field">
            <label htmlFor="title">Note Title</label>
            <input
              id="title"
              name="title"
              type="text"
              placeholder="Enter note title"
              value={formData.title}
              onChange={handleChange}
              required
            />
          </div>

          <div className="upload-field">
            <label htmlFor="description">Description</label>
            <textarea
              id="description"
              name="description"
              rows="4"
              placeholder="Briefly describe what this note contains"
              value={formData.description}
              onChange={handleChange}
              required
            />
          </div>

          <div className="upload-row">
            <div className="upload-field">
              <label htmlFor="college">College Name</label>
              <select id="college" name="college" value={formData.college} onChange={handleChange} required>
                <option value="">Select college</option>
                <option value="ABC College">ABC College</option>
                <option value="XYZ Institute">XYZ Institute</option>
                <option value="PQR University">PQR University</option>
              </select>
            </div>

            <div className="upload-field">
              <label htmlFor="department">Branch / Department</label>
              <select id="department" name="department" value={formData.department} onChange={handleChange} required>
                <option value="">Select department</option>
                <option value="Computer Science">Computer Science</option>
                <option value="Information Science">Information Science</option>
                <option value="Electronics">Electronics</option>
                <option value="Mechanical">Mechanical</option>
                <option value="Civil">Civil</option>
                <option value="MBA">MBA</option>
              </select>
            </div>
          </div>

          <div className="upload-row">
            <div className="upload-field">
              <label htmlFor="semester">Semester</label>
              <select id="semester" name="semester" value={formData.semester} onChange={handleChange} required>
                <option value="">Select semester</option>
                {Array.from({ length: 8 }, (_, index) => (
                  <option key={index + 1} value={index + 1}>
                    {index + 1}
                  </option>
                ))}
              </select>
            </div>

            <div className="upload-field">
              <label htmlFor="subject">Subject</label>
              <input
                id="subject"
                name="subject"
                type="text"
                placeholder="Enter subject"
                value={formData.subject}
                onChange={handleChange}
                required
              />
            </div>
          </div>

          <div className="upload-field upload-file">
            <label htmlFor="pdfFile">PDF Upload</label>
            <input id="pdfFile" type="file" accept="application/pdf" onChange={handleFileChange} required />
            {file && (
              <div className="upload-file-info">
                <span>{file.name}</span>
                <span>{(file.size / 1024 / 1024).toFixed(2)} MB</span>
              </div>
            )}
          </div>

          {error && <p className="upload-error">{error}</p>}
          {success && <p className="upload-success">{success}</p>}

          <button className="upload-button" type="submit" disabled={isUploading}>
            {isUploading ? "Uploading..." : "Upload Notes"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default Upload;