import { useEffect, useState } from "react";
import { formatDate, getCategories, getMemories, getYears, resetArchive } from "../api";
import type { Memory } from "../types";

type Props = {
  refreshKey: number;
  onOpenMemory: (memory: Memory) => void;
  onReset: () => void;
};

export default function Archive({ refreshKey, onOpenMemory, onReset }: Props) {
  const [query, setQuery] = useState("");
  const [year, setYear] = useState("");
  const [month, setMonth] = useState("");
  const [category, setCategory] = useState("");
  const [years, setYears] = useState<number[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getYears().then((data) => setYears(data.years)).catch(() => undefined);
    getCategories().then((data) => setCategories(data.categories)).catch(() => undefined);
  }, [refreshKey]);

  useEffect(() => {
    setLoading(true);
    setError("");
    getMemories({ q: query, year, month, category })
      .then((data) => setMemories(data.memories))
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [query, year, month, category, refreshKey]);

  return (
    <section className="archive-page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Archive</p>
          <h1>All memories</h1>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn ghost"
            onClick={async () => {
              if (!window.confirm("Reset the archive? All memories will be deleted.")) return;
              try {
                await resetArchive();
                onReset();
              } catch (err) {
                setError(err instanceof Error ? err.message : "Could not reset archive");
              }
            }}
          >
            Reset archive
          </button>
        </div>
      </header>
      <div className="archive-filters">
        <input
          dir="auto"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search memories"
          aria-label="Search memories"
        />
        <select value={year} onChange={(event) => setYear(event.target.value)} aria-label="Year">
          <option value="">All years</option>
          {years.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
        <select value={month} onChange={(event) => setMonth(event.target.value)} aria-label="Month">
          <option value="">All months</option>
          {Array.from({ length: 12 }, (_, index) => (
            <option key={index + 1} value={index + 1}>
              {index + 1}
            </option>
          ))}
        </select>
        <select
          value={category}
          onChange={(event) => setCategory(event.target.value)}
          aria-label="Category"
        >
          <option value="">All categories</option>
          {categories.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>
      {error ? <p className="banner error">{error}</p> : null}
      {loading ? <p className="muted">Loading archive…</p> : null}
      {!loading && memories.length === 0 ? (
        <div className="empty-state">
          <h2>No memories found</h2>
          <p>Try another search, or add a memory from the assistant.</p>
        </div>
      ) : (
        <ul className="archive-grid">
          {memories.map((memory) => (
            <li key={memory.id}>
              <button type="button" onClick={() => onOpenMemory(memory)}>
                {memory.thumbnail_url ? (
                  <img src={memory.thumbnail_url} alt="" />
                ) : (
                  <span className="thumb-fallback large" />
                )}
                <small>{formatDate(memory.event_date)}</small>
                <strong dir="auto">{memory.title}</strong>
                <span dir="auto">{memory.category || "Uncategorized"}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
