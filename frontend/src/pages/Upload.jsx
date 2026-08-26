import { useState } from "react";
import "../styles/Upload.css";

function Upload() {
  const [uploadType, setUploadType] = useState("notes");
  const emptyFormData = {
    title: "",
    description: "",
    college: "",
    department: "",
    semester: "",
    subject: "",
    year: "",
  };
  const [notesFormData, setNotesFormData] = useState({ ...emptyFormData });
  const [questionPaperFormData, setQuestionPaperFormData] = useState({ ...emptyFormData });
  const [notesFile, setNotesFile] = useState(null);
  const [questionPaperFile, setQuestionPaperFile] = useState(null);
  const [notesCustomCollege, setNotesCustomCollege] = useState("");
  const [questionPaperCustomCollege, setQuestionPaperCustomCollege] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isUploading, setIsUploading] = useState(false);

  const formData = uploadType === "notes" ? notesFormData : questionPaperFormData;
  const file = uploadType === "notes" ? notesFile : questionPaperFile;
  const customCollege = uploadType === "notes" ? notesCustomCollege : questionPaperCustomCollege;

  const handleChange = (e) => {
    const { name, value } = e.target;
    const updateFormData = uploadType === "notes" ? setNotesFormData : setQuestionPaperFormData;
    updateFormData((prev) => ({ ...prev, [name]: value }));
    if (error) setError("");
    if (success) setSuccess("");
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];

    if (!selectedFile) {
      if (uploadType === "notes") setNotesFile(null);
      else setQuestionPaperFile(null);
      setError("");
      return;
    }

    if (selectedFile.type !== "application/pdf") {
      if (uploadType === "notes") setNotesFile(null);
      else setQuestionPaperFile(null);
      setError("Only PDF files are allowed.");
      return;
    }

    if (uploadType === "notes") setNotesFile(selectedFile);
    else setQuestionPaperFile(selectedFile);
    setError("");
    if (success) setSuccess("");
  };

  const handleCustomCollegeChange = (e) => {
    const updateCustomCollege = uploadType === "notes" ? setNotesCustomCollege : setQuestionPaperCustomCollege;
    updateCustomCollege(e.target.value);
    if (error) setError("");
    if (success) setSuccess("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const collegeValue = formData.college === "Other" ? customCollege.trim() : formData.college;

    if (
      !formData.title.trim() ||
      !formData.description.trim() ||
      !collegeValue ||
      !formData.department ||
      !formData.semester ||
      !formData.subject ||
      (uploadType === "question" && !formData.year) ||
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
    uploadData.append("college", collegeValue);
    uploadData.append("department", formData.department);
    uploadData.append("semester", formData.semester);
    uploadData.append("subject", formData.subject);
    if (uploadType === "question") uploadData.append("year", formData.year);
    uploadData.append("pdf", file);
    const userEmail = window.localStorage.getItem("userEmail");
    if (userEmail) {
      uploadData.append("uploader_email", userEmail);
    }

    try {
      const endpoint = uploadType === "notes" ? "upload-note" : "upload-question-paper";
      const response = await fetch(`http://127.0.0.1:5000/api/${endpoint}`, {
        method: "POST",
        body: uploadData,
      });

      const result = await response.json();

      if (!response.ok || !result.success) {
        throw new Error(result.message || "Upload failed.");
      }

      setSuccess(uploadType === "notes" ? "Note uploaded successfully!" : "Question paper uploaded successfully!");
      if (uploadType === "notes") {
        setNotesFormData({ ...emptyFormData });
        setNotesFile(null);
        setNotesCustomCollege("");
      } else {
        setQuestionPaperFormData({ ...emptyFormData });
        setQuestionPaperFile(null);
        setQuestionPaperCustomCollege("");
      }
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
        <div className="upload-tabs" role="tablist" aria-label="Upload type">
          <button
            type="button"
            role="tab"
            aria-selected={uploadType === "notes"}
            className={`upload-tab${uploadType === "notes" ? " active" : ""}`}
            onClick={() => { setUploadType("notes"); setError(""); setSuccess(""); }}
          >
            <span aria-hidden="true">📚</span> Upload Notes
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={uploadType === "question"}
            className={`upload-tab${uploadType === "question" ? " active" : ""}`}
            onClick={() => { setUploadType("question"); setError(""); setSuccess(""); }}
          >
            <span aria-hidden="true">📄</span> Upload Question Paper
          </button>
        </div>
        <div className="upload-header">
          <span className="upload-badge">Share knowledge</span>
          <h1>{uploadType === "notes" ? "Upload Notes" : "Upload Question Paper"}</h1>
          <p>Share study material with others in your college community.</p>
        </div>

        <form className="upload-form" onSubmit={handleSubmit}>
          <div className="upload-field">
            <label htmlFor="title">{uploadType === "notes" ? "Note Title" : "Question Paper Title"}</label>
            <input
              id="title"
              name="title"
              type="text"
              placeholder={uploadType === "notes" ? "Enter note title" : "Enter question paper title"}
              value={formData.title}
              onChange={handleChange}
              required
            />
          </div>

          {uploadType === "question" && <div className="upload-field">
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
          </div>}

          <div className="upload-row">
            <div className="upload-field">
              <label htmlFor="college">College Name</label>
              <select id="college" name="college" value={formData.college} onChange={handleChange} required>
                <option value="">Select college</option>
                <option value="ABC College">ABC College</option>
                <option value="XYZ Institute">XYZ Institute</option>
                <option value="PQR University">PQR University</option>
                <option value="Other">Other</option>
              </select>
              {formData.college === "Other" && (
                <div className="upload-custom-college">
                  <label htmlFor="customCollege">Enter College Name</label>
                  <input
                    id="customCollege"
                    type="text"
                    placeholder="Enter your college name"
                    value={customCollege}
                    onChange={handleCustomCollegeChange}
                    required
                  />
                </div>
              )}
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

          <div className="upload-field">
            <label htmlFor="year">Year</label>
            <input
              id="year"
              name="year"
              type="text"
              placeholder="Enter year"
              value={formData.year}
              onChange={handleChange}
              required
            />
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
            {isUploading ? "Uploading..." : uploadType === "notes" ? "Upload Notes" : "Upload Question Paper"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default Upload;