import "./Footer.css";

function Footer() {
  return (
    <footer className="footer">
      <div className="footer-container">

        <div className="footer-section">
          <h2>📚 College Notes Hub</h2>
          <p>
            A platform where students can upload, download, and share notes,
            assignments, and previous year question papers.
          </p>
        </div>

        <div className="footer-section">
          <h3>Quick Links</h3>
          <ul>
            <li>Home</li>
            <li>Notes</li>
            <li>Assignments</li>
            <li>Question Papers</li>
            <li>Upload</li>
          </ul>
        </div>

        <div className="footer-section">
          <h3>Contact</h3>
          <p>Email: support@collegenoteshub.com</p>
          <p>Phone: +91 9876543210</p>
          <p>India</p>
        </div>

      </div>

      <div className="footer-bottom">
        © 2025 College Notes Hub | All Rights Reserved
      </div>
    </footer>
  );
}

export default Footer;