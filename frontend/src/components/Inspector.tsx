import { useState } from "react";
import { formatDate } from "../api";
import type { Memory } from "../types";
import MemoryForm from "./MemoryForm";

type Props = {
  memory: Memory | null;
  onClose: () => void;
  onEditSave: (memory: Memory, draft: {
    title: string;
    description: string;
    event_date: string;
    category: string;
    tags: string;
  }) => Promise<void>;
  onDelete: (memory: Memory) => Promise<void>;
};

export default function Inspector({ memory, onClose, onEditSave, onDelete }: Props) {
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState("");

  if (!memory) {
    return (
      <aside className="inspector is-empty">
        <p>Select a memory to inspect it.</p>
      </aside>
    );
  }

  const photo = memory.media[0];

  return (
    <aside className="inspector">
      {photo ? (
        <img className="inspector-photo" src={photo.preview_url} alt="" />
      ) : (
        <div className="inspector-photo placeholder" />
      )}
      {photo?.mime_type === "application/pdf" ? (
        <a className="pdf-link" href={photo.original_url} target="_blank" rel="noreferrer">
          Open PDF
        </a>
      ) : null}
      <p className="inspector-date">{formatDate(memory.event_date)}</p>
      {memory.is_demo ? <p className="demo-label">Demo memory</p> : null}
      {editing ? (
        <MemoryForm
          initial={memory}
          submitLabel="Save changes"
          onCancel={() => setEditing(false)}
          onSubmit={async (draft) => {
            await onEditSave(memory, draft);
            setEditing(false);
          }}
        />
      ) : (
        <>
          <h2 dir="auto">{memory.title}</h2>
          <p className="inspector-copy" dir="auto">
            {memory.description || "No description."}
          </p>
          <dl className="inspector-meta">
            <div>
              <dt>Category</dt>
              <dd dir="auto">{memory.category || "—"}</dd>
            </div>
            <div>
              <dt>Tags</dt>
              <dd dir="auto">{memory.tags.length ? memory.tags.join(", ") : "—"}</dd>
            </div>
          </dl>
          {memory.media.length > 1 ? (
            <div className="inspector-thumbs">
              {memory.media.map((item) => (
                <img key={item.id} src={item.thumb_url} alt="" />
              ))}
            </div>
          ) : null}
        </>
      )}
      {error ? <p className="form-error">{error}</p> : null}
      {confirmDelete ? (
        <div className="confirm-box">
          <p>Delete this memory permanently?</p>
          <div className="form-actions">
            <button type="button" className="btn ghost" onClick={() => setConfirmDelete(false)}>
              Cancel
            </button>
            <button
              type="button"
              className="btn danger"
              onClick={async () => {
                try {
                  await onDelete(memory);
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not delete");
                }
              }}
            >
              Delete
            </button>
          </div>
        </div>
      ) : (
        <div className="inspector-actions">
          <button type="button" className="btn ghost" onClick={() => setEditing(true)}>
            Edit
          </button>
          <button type="button" className="btn gold" onClick={onClose}>
            Close
          </button>
        </div>
      )}
      {!editing && !confirmDelete ? (
        <button type="button" className="text-danger" onClick={() => setConfirmDelete(true)}>
          Delete memory
        </button>
      ) : null}
    </aside>
  );
}
