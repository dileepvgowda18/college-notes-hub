import { useEffect, useState } from "react";
import "./CommentsModal.css";
import { useAuth } from "../../context/AuthContext";

export default function CommentsModal({ note, onClose, apiBaseUrl, onCommentChange }) {
  const { user } = useAuth();
  const [comments, setComments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [text, setText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [toast, setToast] = useState({ visible: false, message: "" });

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await fetch(`${apiBaseUrl}/api/comments/${note.id}`);
        const data = await res.json();
        if (res.ok && data.comments) setComments(data.comments);
      } catch (err) {}
      setLoading(false);
    };
    load();
  }, [note, apiBaseUrl]);

  const showToast = (msg) => {
    setToast({ visible: true, message: msg });
    setTimeout(() => setToast({ visible: false, message: "" }), 2000);
  };

  const submit = async () => {
    if (!user || !user.email) return showToast("Please login to comment.");
    if (!text.trim()) return showToast("Comment cannot be empty.");
    setSubmitting(true);
    try {
      const res = await fetch(`${apiBaseUrl}/api/comments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note_id: note.id, user_email: user.email, user_name: user.name || user.email, comment: text.trim() }),
      });
      const body = await res.json();
      if (res.ok && body.success) {
        setComments((prev) => [body.comment, ...prev]);
        setText("");
        showToast("Comment posted");
        if (onCommentChange) onCommentChange();
      } else {
        showToast(body.message || "Unable to post comment");
      }
    } catch (err) {
      showToast("Unable to post comment");
    }
    setSubmitting(false);
  };

  const deleteComment = async (id, authorEmail) => {
    if (!user || !user.email) return showToast("Please login to delete.");
    if (String(authorEmail) !== String(user.email)) return showToast("Unauthorized");
    try {
      const res = await fetch(`${apiBaseUrl}/api/comments/${id}?user_email=${encodeURIComponent(user.email)}`, { method: "DELETE" });
      const body = await res.json();
      if (res.ok && body.success) {
        setComments((prev) => prev.filter((c) => c.id !== id));
        showToast("Comment deleted");
        if (onCommentChange) onCommentChange();
      } else {
        showToast(body.message || "Unable to delete comment");
      }
    } catch (err) {
      showToast("Unable to delete comment");
    }
  };

  return (
    <div className="modal-overlay" onMouseDown={onClose}>
      <div className="modal-card comments-modal" onMouseDown={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Comments</h3>
          <button className="modal-close" onClick={onClose} aria-label="Close">✕</button>
        </div>

        <div className="modal-body">
          <div className="comment-form">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={user ? "Write a comment..." : "Login to post a comment"}
              rows={3}
            />
            <div className="comment-actions">
              <button className="note-action note-action--primary" onClick={submit} disabled={submitting}>{submitting ? "Posting..." : "Post Comment"}</button>
            </div>
          </div>

          <div className="comments-list">
            {loading && <p>Loading comments...</p>}
            {!loading && comments.length === 0 && <p>No comments yet.</p>}
            {!loading && comments.map((c) => (
              <div className="comment-item" key={c.id}>
                <div className="comment-meta">
                  <strong>{c.user_name || c.name || 'User'}</strong>
                  <span className="comment-time">{c.created_at}</span>
                </div>
                <div className="comment-body">{c.comment}</div>
                {user && String(user.email) === String(c.user_email) ? (
                  <button className="comment-delete" onClick={() => deleteComment(c.id, c.user_email)}>Delete</button>
                ) : null}
              </div>
            ))}
          </div>
        </div>

        {toast.visible && <div className="toast toast--show">{toast.message}</div>}
      </div>
    </div>
  );
}
