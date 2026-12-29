import { useState, type FormEvent } from "react";
import type { Memory, MemoryDraft } from "../types";

type Props = {
  initial?: Memory | null;
  submitLabel: string;
  onSubmit: (draft: MemoryDraft) => Promise<void>;
  onCancel?: () => void;
};

export default function MemoryForm({ initial, submitLabel, onSubmit, onCancel }: Props) {
  const [draft, setDraft] = useState<MemoryDraft>({
    title: initial?.title ?? "",
    description: initial?.description ?? "",
    event_date: initial?.event_date ?? "",
    category: initial?.category ?? "",
    tags: initial?.tags.join(", ") ?? "",
  });
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      await onSubmit(draft);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="memory-form" onSubmit={handleSubmit}>
      <label>
        Title
        <input
          dir="auto"
          value={draft.title}
          onChange={(event) => setDraft({ ...draft, title: event.target.value })}
          required
        />
      </label>
      <label>
        Event date
        <input
          type="date"
          value={draft.event_date}
          onChange={(event) => setDraft({ ...draft, event_date: event.target.value })}
          required
        />
      </label>
      <label>
        Description
        <textarea
          dir="auto"
          rows={4}
          value={draft.description}
          onChange={(event) => setDraft({ ...draft, description: event.target.value })}
        />
      </label>
      <label>
        Category
        <input
          dir="auto"
          value={draft.category}
          onChange={(event) => setDraft({ ...draft, category: event.target.value })}
        />
      </label>
      <label>
        Tags
        <input
          dir="auto"
          value={draft.tags}
          onChange={(event) => setDraft({ ...draft, tags: event.target.value })}
          placeholder="comma separated"
        />
      </label>
      {error ? <p className="form-error">{error}</p> : null}
      <div className="form-actions">
        {onCancel ? (
          <button type="button" className="btn ghost" onClick={onCancel}>
            Cancel
          </button>
        ) : null}
        <button type="submit" className="btn gold" disabled={pending}>
          {pending ? "Saving…" : submitLabel}
        </button>
      </div>
    </form>
  );
}
