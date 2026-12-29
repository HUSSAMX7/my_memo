import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  createMemory,
  formatDate,
  getConversation,
  streamChat,
  uploadMedia,
} from "../api";
import type { AppStatus, ChatMessage, MediaItem, Memory } from "../types";
import MemoryForm from "./MemoryForm";

type Props = {
  status: AppStatus | null;
  refreshKey: number;
  onSaved: () => void;
  onEditMemory: (memory: Memory) => void;
};

export default function Assistant({ status, refreshKey, onSaved, onEditMemory }: Props) {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [text, setText] = useState("");
  const [attachments, setAttachments] = useState<MediaItem[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [showManual, setShowManual] = useState(false);
  const [lastAttempt, setLastAttempt] = useState<{ text: string; attachments: MediaItem[] } | null>(
    null,
  );
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const assistant = status?.assistant ?? status?.hermes;
  const hermesReady = Boolean(assistant?.available);

  useEffect(() => {
    getConversation()
      .then((data) => {
        setConversationId(data.conversation.id);
        setMessages(data.messages);
      })
      .catch((err: Error) => setError(err.message));
  }, [refreshKey]);

  useEffect(() => {
    if (searchParams.get("compose") === "1") {
      composerRef.current?.focus();
    }
  }, [searchParams]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, pending]);

  async function send(retryText?: string, retryAttachments?: MediaItem[]) {
    const outgoing = (retryText ?? text).trim();
    const files = retryAttachments === undefined ? attachments : retryAttachments;
    if (!outgoing && files.length === 0) return;
    setPending(true);
    setError("");
    setLastAttempt({ text: outgoing, attachments: files });
    setText("");
    setAttachments([]);
    try {
      await streamChat(
        {
          text: outgoing,
          attachment_ids: files.map((item) => item.id),
          conversation_id: conversationId,
        },
        (event, data) => {
          if (event === "user_message") {
            const message = data.message as ChatMessage;
            setConversationId(String(data.conversation_id));
            setMessages((current) => [...current, { ...message, attachments: files }]);
          }
          if (event === "assistant_start") {
            const message = data.message as ChatMessage;
            setMessages((current) => [...current, { ...message, text: "" }]);
          }
          if (event === "assistant_delta") {
            const delta = String(data.text ?? "");
            setMessages((current) => {
              const next = [...current];
              const last = next[next.length - 1];
              if (last?.role === "assistant") {
                next[next.length - 1] = { ...last, text: `${last.text}${delta}` };
              }
              return next;
            });
          }
          if (event === "assistant_done") {
            const message = data.message as ChatMessage;
            const memories = (data.memories as Memory[]) ?? [];
            setMessages((current) => {
              const next = [...current];
              next[next.length - 1] = { ...message, memories };
              return next;
            });
            if (memories.length) onSaved();
          }
          if (event === "error") {
            setError(String(data.detail ?? "The assistant could not reply."));
          }
        },
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send");
      setText(outgoing);
      setAttachments(files);
    } finally {
      setPending(false);
    }
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await send();
  }

  function onComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    if (!pending) void send();
  }

  async function onPickFile(file: File | undefined) {
    if (!file) return;
    try {
      const media = await uploadMedia(file);
      setAttachments(media.pages?.length ? media.pages : [media]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not attach file");
    }
  }

  return (
    <section className="assistant-page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Assistant</p>
          <h1>Memory assistant</h1>
          <p className={`hermes-line${hermesReady ? " is-on" : ""}`}>
            {assistant?.detail ?? "Checking assistant…"}
          </p>
        </div>
      </header>

      {!hermesReady ? (
        <div className="banner">
          <p>
            The assistant is not available, so ATHAR will not invent a reply. Add OPENAI_API_KEY to
            .env and restart the API, or save a memory manually.
          </p>
          <button type="button" className="btn ghost" onClick={() => setShowManual((value) => !value)}>
            {showManual ? "Hide manual form" : "Save a memory manually"}
          </button>
        </div>
      ) : null}

      {showManual ? (
        <MemoryForm
          submitLabel="Save memory"
          onSubmit={async (draft) => {
            await createMemory({
              title: draft.title,
              description: draft.description,
              event_date: draft.event_date,
              category: draft.category,
              tags: draft.tags.split(",").map((item) => item.trim()).filter(Boolean),
              media_ids: attachments.map((item) => item.id),
            });
            setShowManual(false);
            onSaved();
            navigate("/archive");
          }}
        />
      ) : null}

      <div className="chat-log">
        {messages.length === 0 ? (
          <p className="empty-copy">Tell me what happened. You can attach a photo or PDF.</p>
        ) : null}
        {messages.map((message) => (
          <article key={message.id} className={`bubble ${message.role}`}>
            {message.attachments?.map((item) => (
              <img key={item.id} src={item.preview_url} alt="" />
            ))}
            <p dir="auto">{message.text}</p>
            {message.memories?.map((memory) => (
              <div key={memory.id} className="confirm-card">
                {memory.thumbnail_url ? <img src={memory.thumbnail_url} alt="" /> : null}
                <div>
                  <strong dir="auto">{memory.title}</strong>
                  <small>{formatDate(memory.event_date)}</small>
                  <small>{memory.category || "Uncategorized"}</small>
                </div>
                <div className="confirm-actions">
                  <Link to={memory.map_path}>View in map</Link>
                  <button type="button" onClick={() => onEditMemory(memory)}>
                    Edit
                  </button>
                </div>
              </div>
            ))}
          </article>
        ))}
        {pending ? <p className="muted">Waiting for a reply…</p> : null}
        <div ref={endRef} />
      </div>

      {error ? (
        <div className="banner error">
          <p>{error}</p>
          <button
            type="button"
            className="btn ghost"
            onClick={() => send(lastAttempt?.text, lastAttempt?.attachments ?? [])}
          >
            Retry
          </button>
        </div>
      ) : null}

      <form className="composer" onSubmit={onSubmit}>
        {attachments.length ? (
          <div className="attachment-preview">
            {attachments.map((item) => (
              <img key={item.id} src={item.thumb_url} alt="" />
            ))}
            <button type="button" onClick={() => setAttachments([])}>
              Remove
            </button>
          </div>
        ) : null}
        <div className="composer-row">
          <button type="button" className="icon-btn" onClick={() => fileRef.current?.click()} aria-label="Attach photo or PDF">
            ⌁
          </button>
          <textarea
            ref={composerRef}
            dir="auto"
            rows={1}
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onComposerKey}
            placeholder="Tell me what happened…"
            disabled={pending}
          />
          <button type="submit" className="btn gold" disabled={pending || (!text.trim() && attachments.length === 0)}>
            Send
          </button>
        </div>
        <input
          ref={fileRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif,application/pdf"
          hidden
          onChange={(event) => {
            void onPickFile(event.target.files?.[0]);
            event.target.value = "";
          }}
        />
      </form>
    </section>
  );
}
