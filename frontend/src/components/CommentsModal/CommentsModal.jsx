import { useCallback, useEffect, useState } from "react";
import "./CommentsModal.css";
import { useAuth } from "../../context/AuthContext";

export default function CommentsModal({ note, onClose, apiBaseUrl, onCommentChange }) {
  const { user } = useAuth();
  const [comments, setComments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [text, setText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [deleting, setDeleting] = useState(new Set());
  const [toast, setToast] = useState({ visible: false, message: "" });

  const loadComments = useCallback(async () => {
    setLoading(true);
    setLoadError(false);
    try {
      const res = await fetch(`${apiBaseUrl}/api/comments/${note.id}`);
      const data = await res.json();
      if (!res.ok || !data.comments) throw new Error("Unable to load comments");
      setComments(data.comments);
    } catch (err) {
      setLoadError(true);
    } finally {
      setLoading(false);
    }
  }, [apiBaseUrl, note.id]);

  useEffect(() => { loadComments(); }, [loadComments]);

  const showToast = (msg) => {
    setToast({ visible: true, message: msg });
    setTimeout(() => setToast({ visible: false, message: "" }), 2000);
  };

  const submit = async () => {
    if (submitting) return;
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
    if (deleting.has(id)) return;
    if (!user || !user.email) return showToast("Please login to delete.");
    if (String(authorEmail) !== String(user.email)) return showToast("Unauthorized");
    setDeleting((pending) => new Set(pending).add(id));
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
    } finally {
      setDeleting((pending) => {
        const next = new Set(pending);
        next.delete(id);
        return next;
      });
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
            <label className="comments-label" htmlFor="comment-text">Write a comment</label>
            <textarea
              id="comment-text"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={user ? "Write a comment..." : "Login to post a comment"}
              rows={3}
            />
            <div className="comment-actions">
              <button className="note-action note-action--primary" onClick={submit} disabled={submitting || !text.trim()}>{submitting ? "Posting..." : "Post Comment"}</button>
            </div>
          </div>

          <div className="comments-list">
            {loading && <p className="comments-status">Loading comments...</p>}
            {!loading && loadError && <div className="comments-status comments-status--error"><span>Unable to load comments.</span><button type="button" onClick={loadComments}>Try Again</button></div>}
            {!loading && !loadError && comments.length === 0 && <p className="comments-status">No comments yet. Start the conversation.</p>}
            {!loading && !loadError && comments.map((c) => (
              <div className="comment-item" key={c.id}>
                <div className="comment-meta">
                  <strong>{c.user_name || c.name || 'User'}</strong>
                  <span className="comment-time">{c.created_at}</span>
                </div>
                <div className="comment-body">{c.comment}</div>
                {user && String(user.email) === String(c.user_email) ? (
                  <button className="comment-delete" disabled={deleting.has(c.id)} onClick={() => deleteComment(c.id, c.user_email)}>{deleting.has(c.id) ? "Deleting..." : "Delete"}</button>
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
