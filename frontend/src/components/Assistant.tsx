import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  createMemory,
  formatDate,
  getConversation,
  resetConversation,
  streamChat,
  transcribeAudio,
  uploadMedia,
} from "../api";
import type { AppStatus, ChatMessage, MediaItem, Memory } from "../types";
import MemoryForm from "./MemoryForm";

type ComposerAttachment = {
  root: MediaItem;
  items: MediaItem[];
};

function attachmentFromUpload(media: MediaItem): ComposerAttachment {
  const items = media.pages?.length ? media.pages : [media];
  return { root: media, items };
}

function attachmentSummary(item: MediaItem) {
  const pageCount = item.pages?.length ?? 1;
  if (item.mime_type === "application/pdf") {
    return pageCount === 1 ? "PDF · 1 page" : `PDF · ${pageCount} pages`;
  }
  return "Photo";
}

function AttachIcon() {
  return (
    <svg className="composer-tool-svg" viewBox="0 0 24 24" aria-hidden focusable="false">
      <path
        fill="currentColor"
        d="M5 5a4 4 0 0 1 4-4h5.5a5.5 5.5 0 0 1 0 11H9a2.5 2.5 0 0 1 0-5h6.5a1 1 0 1 1 0 2H9a.5.5 0 0 0 0 1h5.5a3.5 3.5 0 0 0 0-7H9a2 2 0 0 0-2 2v11a3 3 0 0 0 6 0V8a1 1 0 1 1 2 0v9a5 5 0 0 1-10 0V5z"
      />
    </svg>
  );
}

function MicIcon() {
  return (
    <svg className="composer-tool-svg" viewBox="0 0 24 24" aria-hidden focusable="false">
      <path
        fill="currentColor"
        d="M12 14a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v5a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z"
      />
    </svg>
  );
}

function MemoryThumb({ url }: { url: string | null }) {
  const [broken, setBroken] = useState(false);
  if (!url || broken) {
    return <div className="chat-memory-thumb is-empty" aria-hidden />;
  }
  return (
    <img
      className="chat-memory-thumb"
      src={url}
      alt=""
      onError={() => setBroken(true)}
    />
  );
}

function MessageAttachment({ item }: { item: MediaItem }) {
  return (
    <div className={`message-attachment${item.mime_type === "application/pdf" ? " is-pdf" : ""}`}>
      <img src={item.preview_url} alt="" />
      <div className="message-attachment-meta">
        <strong dir="auto">{item.original_filename}</strong>
        <span>{attachmentSummary(item)}</span>
      </div>
    </div>
  );
}

type Props = {
  status: AppStatus | null;
  refreshKey: number;
  onSaved: () => void;
  onReset: () => void;
  onEditMemory: (memory: Memory) => void;
};

export default function Assistant({ status, refreshKey, onSaved, onReset, onEditMemory }: Props) {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [text, setText] = useState("");
  const [attachment, setAttachment] = useState<ComposerAttachment | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [showManual, setShowManual] = useState(false);
  const [lastAttempt, setLastAttempt] = useState<{
    text: string;
    attachment: ComposerAttachment | null;
  } | null>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const assistant = status?.assistant ?? status?.hermes;
  const hermesReady = Boolean(assistant?.available);
  const voiceReady = hermesReady;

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

  useEffect(() => {
    const recorder = recorderRef.current;
    return () => {
      recorder?.stop();
      recorder?.stream.getTracks().forEach((track) => track.stop());
    };
  }, []);

  async function finishVoiceRecording() {
    setRecording(false);
    const blob = new Blob(chunksRef.current, {
      type: chunksRef.current[0]?.type || "audio/webm",
    });
    chunksRef.current = [];
    if (blob.size < 1) {
      setError("Recording was too short.");
      return;
    }
    setTranscribing(true);
    setError("");
    try {
      const file = new File([blob], "recording.webm", { type: blob.type || "audio/webm" });
      const result = await transcribeAudio(file);
      const piece = result.text.trim();
      if (piece) {
        setText((current) => (current.trim() ? `${current.trimEnd()}\n${piece}` : piece));
        composerRef.current?.focus();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not transcribe voice");
    } finally {
      setTranscribing(false);
    }
  }

  async function toggleVoice() {
    if (transcribing || pending) return;
    if (recording) {
      recorderRef.current?.stop();
      return;
    }
    if (!voiceReady) {
      setError("Voice input needs OPENAI_API_KEY in .env and a restarted API.");
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser cannot use the microphone.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const preferred = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"];
      const mimeType = preferred.find((type) => MediaRecorder.isTypeSupported(type)) ?? "";
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        void finishVoiceRecording();
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
      setError("");
    } catch {
      setError("Microphone access was blocked.");
    }
  }

  async function send(retryText?: string, retryAttachment?: ComposerAttachment | null) {
    const outgoing = (retryText ?? text).trim();
    const bundle = retryAttachment === undefined ? attachment : retryAttachment;
    const mediaIds = bundle?.items.map((item) => item.id) ?? [];
    if (!outgoing && mediaIds.length === 0) return;
    setPending(true);
    setError("");
    setLastAttempt({ text: outgoing, attachment: bundle });
    setText("");
    setAttachment(null);
    try {
      await streamChat(
        {
          text: outgoing,
          attachment_ids: mediaIds,
          conversation_id: conversationId,
        },
        (event, data) => {
          if (event === "user_message") {
            const message = data.message as ChatMessage;
            setConversationId(String(data.conversation_id));
            setMessages((current) => [
              ...current,
              { ...message, attachments: bundle ? [bundle.root] : [] },
            ]);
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
      setAttachment(bundle);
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
      setAttachment(attachmentFromUpload(media));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not attach file");
    }
  }

  return (
    <section className="assistant-page">
      <header className="chat-topbar">
        <h1 className="chat-title">ATHAR</h1>
        <p className={`chat-status${hermesReady ? " is-on" : ""}`} dir="auto">
          {assistant?.detail ?? "Checking assistant…"}
        </p>
        <button
          type="button"
          className="chat-reset-btn"
          onClick={async () => {
            if (!window.confirm("Reset this conversation? Chat messages will be deleted.")) return;
            try {
              const data = await resetConversation();
              setConversationId(data.conversation.id);
              setMessages([]);
              setAttachment(null);
              setError("");
              onReset();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Could not reset conversation");
            }
          }}
        >
          New chat
        </button>
      </header>

      {!hermesReady ? (
        <div className="chat-inline-banner">
          <p dir="auto">
            Add OPENAI_API_KEY to .env and restart the API. ATHAR will not invent replies.
          </p>
          <button type="button" className="chat-reset-btn" onClick={() => setShowManual((value) => !value)}>
            {showManual ? "Hide form" : "Save manually"}
          </button>
        </div>
      ) : null}

      {showManual ? (
        <div className="chat-manual-form">
          <MemoryForm
            submitLabel="Save memory"
            onSubmit={async (draft) => {
              await createMemory({
                title: draft.title,
                description: draft.description,
                event_date: draft.event_date,
                category: draft.category,
                media_ids: attachment?.items.map((item) => item.id) ?? [],
              });
              setShowManual(false);
              onSaved();
              navigate("/archive");
            }}
          />
        </div>
      ) : null}

      <div className="chat-scroll">
        <div className="chat-thread">
          {messages.length === 0 ? (
            <div className="chat-welcome" dir="auto">
              <p className="chat-welcome-title">How can I help you remember today?</p>
              <p className="chat-welcome-sub">
                اكتب بالعربي أو English — ATHAR sets direction automatically. Attach a photo, PDF, or
                use Voice.
              </p>
            </div>
          ) : null}
          {messages.map((message) => {
            const isUser = message.role === "user";
            if (isUser) {
              return (
                <article key={message.id} className="chat-turn is-user">
                  <div className="chat-user-bubble">
                    {message.attachments?.map((item) => (
                      <MessageAttachment key={item.id} item={item} />
                    ))}
                    {message.text ? (
                      <p className="chat-text" dir="auto">
                        {message.text}
                      </p>
                    ) : null}
                  </div>
                </article>
              );
            }
            return (
              <article key={message.id} className="chat-turn is-assistant">
                <div className="chat-assistant-block" dir="auto">
                  {message.attachments?.map((item) => (
                    <MessageAttachment key={item.id} item={item} />
                  ))}
                  {message.text ? <p className="chat-text">{message.text}</p> : null}
                  {message.memories?.map((memory) => (
                    <div key={memory.id} className="chat-memory-card">
                      <MemoryThumb url={memory.thumbnail_url} />
                      <div className="chat-memory-meta" dir="auto">
                        <strong>{memory.title}</strong>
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
                </div>
              </article>
            );
          })}
          {pending ? (
            <article className="chat-turn is-assistant">
              <div className="chat-assistant-block">
                <p className="chat-typing">
                  <span />
                  <span />
                  <span />
                </p>
              </div>
            </article>
          ) : null}
          <div ref={endRef} />
        </div>
      </div>

      <footer className="chat-footer">
        {error ? (
          <div className="chat-error" dir="auto">
            <p>{error}</p>
            <button
              type="button"
              className="chat-reset-btn"
              onClick={() => send(lastAttempt?.text, lastAttempt?.attachment ?? null)}
            >
              Retry
            </button>
          </div>
        ) : null}

        {recording ? (
          <p className="voice-hint" dir="auto">
            Listening… / جاري الاستماع — tap mic to stop
          </p>
        ) : null}
        {transcribing ? (
          <p className="voice-hint" dir="auto">
            Turning speech into text… / جاري التحويل إلى نص
          </p>
        ) : null}

        <form className="chat-composer" onSubmit={onSubmit}>
          {attachment ? (
            <div className="attachment-preview">
              <div
                className={`attachment-chip${attachment.root.mime_type === "application/pdf" ? " is-pdf" : ""}`}
              >
                <img src={attachment.root.thumb_url} alt="" />
                <div className="attachment-chip-meta">
                  <strong dir="auto">{attachment.root.original_filename}</strong>
                  <span>{attachmentSummary(attachment.root)}</span>
                </div>
                <button
                  type="button"
                  className="chat-reset-btn"
                  onClick={() => setAttachment(null)}
                >
                  Remove
                </button>
              </div>
            </div>
          ) : null}
          <textarea
            ref={composerRef}
            className="chat-input"
            dir="auto"
            rows={1}
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onComposerKey}
            placeholder="Message ATHAR / اكتب رسالتك…"
            disabled={pending || transcribing}
          />
          <div className="chat-composer-actions">
            <div className="composer-tools">
              <button
                type="button"
                className="composer-tool"
                onClick={() => fileRef.current?.click()}
                aria-label="Attach a photo or PDF"
                title="Photo or PDF"
              >
                <AttachIcon />
                <span className="composer-tool-label">Photo / PDF</span>
              </button>
              <button
                type="button"
                className={`composer-tool${recording ? " is-recording" : ""}`}
                onClick={() => void toggleVoice()}
                disabled={!voiceReady || pending || transcribing}
                aria-label={recording ? "Stop recording" : "Record your voice"}
                title={voiceReady ? "Voice" : "Voice needs OpenAI"}
              >
                {transcribing ? <span className="composer-tool-busy">…</span> : <MicIcon />}
                <span className="composer-tool-label">{recording ? "Stop" : "Voice"}</span>
              </button>
            </div>
            <button
              type="submit"
              className="chat-send"
              disabled={pending || transcribing || (!text.trim() && !attachment)}
              aria-label="Send message"
            >
              ↑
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
        <p className="chat-footnote" dir="auto">
          Arabic & English — text direction follows what you type. Enter to send, Shift+Enter for a new line.
        </p>
      </footer>
    </section>
  );
}
