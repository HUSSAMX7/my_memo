import type {
  AppStatus,
  ChatMessage,
  MediaItem,
  Memory,
  MonthGraph,
  YearSummary,
} from "./types";

async function parseError(response: Response): Promise<string> {
  if (response.status === 405) {
    return "Method not allowed. Restart the ATHAR API on port 8000, then try again.";
  }
  try {
    const data = (await response.json()) as { detail?: string };
    if (data.detail) return data.detail;
  } catch {
    /* ignore */
  }
  const text = (await response.text().catch(() => "")).trim();
  if (text && text.length < 200) return text;
  return `Request failed (${response.status})`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as T;
}

export function getStatus(): Promise<AppStatus> {
  return request("/api/status");
}

export function getYears(): Promise<{ years: number[] }> {
  return request("/api/years");
}

export function getYearSummary(year: number): Promise<YearSummary> {
  return request(`/api/years/${year}/summary`);
}

export function getMonthGraph(year: number, month: number): Promise<MonthGraph> {
  return request(`/api/years/${year}/months/${month}`);
}

export function getMemories(params: {
  q?: string;
  year?: string;
  month?: string;
  category?: string;
}): Promise<{ count: number; memories: Memory[] }> {
  const search = new URLSearchParams();
  if (params.q) search.set("q", params.q);
  if (params.year) search.set("year", params.year);
  if (params.month) search.set("month", params.month);
  if (params.category) search.set("category", params.category);
  const suffix = search.toString() ? `?${search.toString()}` : "";
  return request(`/api/memories${suffix}`);
}

export function getMemory(id: string): Promise<Memory> {
  return request(`/api/memories/${id}`);
}

export function createMemory(payload: {
  title: string;
  description: string;
  event_date: string;
  category: string;
  media_ids?: string[];
}): Promise<Memory> {
  return request("/api/memories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateMemory(
  id: string,
  payload: Partial<{
    title: string;
    description: string;
    event_date: string;
    category: string;
    media_ids: string[];
  }>,
): Promise<Memory> {
  return request(`/api/memories/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteMemory(id: string): Promise<{ status: string }> {
  return request(`/api/memories/${id}`, { method: "DELETE" });
}

export async function transcribeAudio(file: File): Promise<{ text: string; model: string }> {
  const body = new FormData();
  body.append("file", file);
  return request("/api/transcribe", { method: "POST", body });
}

export async function uploadMedia(file: File): Promise<MediaItem> {
  const body = new FormData();
  body.append("file", file);
  return request("/api/media", { method: "POST", body });
}

export function getConversation(): Promise<{
  conversation: { id: string };
  messages: ChatMessage[];
}> {
  return request("/api/conversation");
}

export function resetConversation(): Promise<{
  conversation: { id: string };
  messages: ChatMessage[];
}> {
  return request("/api/conversation", { method: "DELETE" });
}

export function resetArchive(): Promise<{ removed: number }> {
  return request("/api/archive", { method: "DELETE" });
}

export function getCategories(): Promise<{ categories: string[] }> {
  return request("/api/categories");
}

export function removeDemo(): Promise<unknown> {
  return request("/api/demo", { method: "DELETE" });
}

export function seedDemo(): Promise<unknown> {
  return request("/api/demo/seed", { method: "POST" });
}

export async function streamChat(
  payload: { text: string; attachment_ids: string[]; conversation_id?: string },
  onEvent: (event: string, data: Record<string, unknown>) => void,
): Promise<void> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok || !response.body) {
    throw new Error(await parseError(response));
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      let event = "message";
      const dataLines: string[] = [];
      for (const line of part.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
      }
      if (!dataLines.length) continue;
      onEvent(event, JSON.parse(dataLines.join("\n")) as Record<string, unknown>);
    }
  }
}

export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function monthShort(month: number): string {
  return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][
    month - 1
  ];
}
