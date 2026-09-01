import { useState } from "react";
import { useNavigate } from "react-router-dom";
import "../styles/Upload.css";
import CollegeSelect from "../components/CollegeSelect/CollegeSelect";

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
  const [assignmentFormData, setAssignmentFormData] = useState({ ...emptyFormData });
  const [assignmentFile, setAssignmentFile] = useState(null);
  const [assignmentCustomCollege, setAssignmentCustomCollege] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isUploading, setIsUploading] = useState(false);

  const formData = uploadType === "notes" ? notesFormData : questionPaperFormData;
  const file = uploadType === "notes" ? notesFile : questionPaperFile;
  const customCollege = uploadType === "notes" ? notesCustomCollege : questionPaperCustomCollege;
  const isAssignment = uploadType === "assignment";
  const activeFormData = isAssignment ? assignmentFormData : formData;
  const activeFile = isAssignment ? assignmentFile : file;
  const activeCustomCollege = isAssignment ? assignmentCustomCollege : customCollege;
  const navigate = useNavigate();

  const handleChange = (e) => {
    const { name, value } = e.target;
    const updateFormData = uploadType === "notes" ? setNotesFormData : uploadType === "question" ? setQuestionPaperFormData : setAssignmentFormData;
    updateFormData((prev) => ({ ...prev, [name]: value }));
    if (error) setError("");
    if (success) setSuccess("");
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];

    if (!selectedFile) {
      if (uploadType === "notes") setNotesFile(null);
      else if (uploadType === "question") setQuestionPaperFile(null);
      else setAssignmentFile(null);
      setError("");
      return;
    }

    if (selectedFile.type !== "application/pdf") {
      if (uploadType === "notes") setNotesFile(null);
      else if (uploadType === "question") setQuestionPaperFile(null);
      else setAssignmentFile(null);
      setError("Only PDF files are allowed.");
      return;
    }

    if (uploadType === "notes") setNotesFile(selectedFile);
    else if (uploadType === "question") setQuestionPaperFile(selectedFile);
    else setAssignmentFile(selectedFile);
    setError("");
    if (success) setSuccess("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const collegeValue = activeFormData.college === "Other" ? activeCustomCollege.trim() : activeFormData.college;

    if (
      !activeFormData.title.trim() ||
      !activeFormData.description.trim() ||
      !collegeValue ||
      !activeFormData.department ||
      !activeFormData.semester ||
      !activeFormData.subject ||
      (uploadType !== "notes" && !activeFormData.year) ||
      !activeFile
    ) {
      setError("Please fill in all fields and upload a PDF file.");
      setSuccess("");
      return;
    }

    setError("");
    setSuccess("");
    setIsUploading(true);

    const uploadData = new FormData();
    uploadData.append("title", activeFormData.title);
    uploadData.append("description", activeFormData.description);
    uploadData.append("college", collegeValue);
    uploadData.append("department", activeFormData.department);
    uploadData.append("semester", activeFormData.semester);
    uploadData.append("subject", activeFormData.subject);
    if (uploadType !== "notes") uploadData.append("year", activeFormData.year);
    uploadData.append("pdf", activeFile);
    const userEmail = window.localStorage.getItem("userEmail");
    if (userEmail) {
      uploadData.append("uploader_email", userEmail);
    }

    try {
      const endpoint = uploadType === "notes" ? "upload-note" : uploadType === "question" ? "upload-question-paper" : "upload-assignment";
      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL}/api/${endpoint}`, {
        method: "POST",
        body: uploadData,
      });

      const result = await response.json();

      if (!response.ok || !result.success) {
        throw new Error(result.message || "Upload failed.");
      }

      setSuccess(uploadType === "notes" ? "Note uploaded successfully!" : uploadType === "question" ? "Question paper uploaded successfully!" : "Assignment uploaded successfully!");
      if (uploadType === "notes") {
        setNotesFormData({ ...emptyFormData });
        setNotesFile(null);
        setNotesCustomCollege("");
      } else if (uploadType === "question") {
        setQuestionPaperFormData({ ...emptyFormData });
        setQuestionPaperFile(null);
        setQuestionPaperCustomCollege("");
      } else {
        setAssignmentFormData({ ...emptyFormData });
        setAssignmentFile(null);
        setAssignmentCustomCollege("");
        window.setTimeout(() => navigate("/assignments"), 700);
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
          <button
            type="button"
            role="tab"
            aria-selected={uploadType === "assignment"}
            className={`upload-tab${uploadType === "assignment" ? " active" : ""}`}
            onClick={() => { setUploadType("assignment"); setError(""); setSuccess(""); }}
          >
            <span aria-hidden="true">📝</span> Upload Assignment
          </button>
        </div>
        <div className="upload-header">
          <span className="upload-badge">Share knowledge</span>
          <h1>{uploadType === "notes" ? "Upload Notes" : uploadType === "question" ? "Upload Question Paper" : "Upload Assignment"}</h1>
          <p>Share study material with others in your college community.</p>
        </div>

        <form className="upload-form" onSubmit={handleSubmit}>
          <div className="upload-field">
            <label htmlFor="title">{uploadType === "notes" ? "Note Title" : uploadType === "question" ? "Question Paper Title" : "Assignment Title"}</label>
            <input
              id="title"
              name="title"
              type="text"
              placeholder={uploadType === "notes" ? "Enter note title" : uploadType === "question" ? "Enter question paper title" : "Enter assignment title"}
              value={activeFormData.title}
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
              value={activeFormData.description}
              onChange={handleChange}
              required
            />
          </div>

          <div className="upload-row">
            <div className="upload-field">
              <CollegeSelect
                id={`${uploadType}-college`}
                value={activeFormData.college}
                onChange={(value) => {
                  if (isAssignment) setAssignmentFormData((previous) => ({ ...previous, college: value }));
                  else handleChange({ target: { name: "college", value } });
                  if (value !== "Other") {
                    const clearCustomCollege = isAssignment ? setAssignmentCustomCollege : uploadType === "notes" ? setNotesCustomCollege : setQuestionPaperCustomCollege;
                    clearCustomCollege("");
                  }
                }}
                customValue={activeCustomCollege}
                onCustomChange={(event) => {
                  const updateCustomCollege = isAssignment ? setAssignmentCustomCollege : uploadType === "notes" ? setNotesCustomCollege : setQuestionPaperCustomCollege;
                  updateCustomCollege(event.target.value);
                  if (error) setError("");
                  if (success) setSuccess("");
                }}
              />
            </div>

            <div className="upload-field">
              <label htmlFor="department">Branch / Department</label>
              <select id="department" name="department" value={activeFormData.department} onChange={handleChange} required>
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
              <select id="semester" name="semester" value={activeFormData.semester} onChange={handleChange} required>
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
                value={activeFormData.subject}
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
              value={activeFormData.year}
              onChange={handleChange}
              required
            />
          </div>

          <div className="upload-field upload-file">
            <label htmlFor="pdfFile">PDF Upload</label>
            <input id="pdfFile" type="file" accept="application/pdf" onChange={handleFileChange} required />
            {activeFile && (
              <div className="upload-file-info">
                <span>{activeFile.name}</span>
                <span>{(activeFile.size / 1024 / 1024).toFixed(2)} MB</span>
              </div>
            )}
          </div>

          {error && <p className="upload-error">{error}</p>}
          {success && <p className="upload-success">{success}</p>}

          <button className="upload-button" type="submit" disabled={isUploading}>
            {isUploading ? "Uploading..." : uploadType === "notes" ? "Upload Notes" : uploadType === "question" ? "Upload Question Paper" : "Upload Assignment"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default Upload;
