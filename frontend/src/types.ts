export type MediaItem = {
  id: string;
  memory_id: string | null;
  mime_type: string;
  original_filename: string;
  created_at: string;
  thumb_url: string;
  preview_url: string;
  original_url: string;
  pages?: MediaItem[];
};

export type Memory = {
  id: string;
  title: string;
  description: string;
  event_date: string;
  year: number;
  month: number;
  day: number;
  category: string;
  tags: string[];
  original_user_text: string;
  source_message_id: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  media: MediaItem[];
  thumbnail_url: string | null;
  map_path: string;
};

export type MonthSummary = {
  month: number;
  name: string;
  count: number;
  days: { day: number; count: number }[];
  preview: Memory[];
};

export type YearSummary = {
  year: number;
  total: number;
  demo_count: number;
  months: MonthSummary[];
};

export type MonthGraph = {
  year: number;
  month: number;
  name: string;
  count: number;
  day_count: number;
  days: { day: number; date: string; memories: Memory[] }[];
};

export type HermesStatus = {
  configured: boolean;
  available: boolean;
  mode: string;
  detail: string;
  model: string | null;
  base_url: string | null;
};

export type AppStatus = {
  app: string;
  timezone: string;
  assistant?: HermesStatus;
  hermes: HermesStatus;
  demo: { present: boolean; count: number; removed: boolean; seeded: boolean };
};

export type ChatMessage = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | string;
  text: string;
  created_at: string;
  attachment_ids: string[];
  memory_ids: string[];
  status: string;
  error: string | null;
  attachments?: MediaItem[];
  memories?: Memory[];
};

export type MemoryDraft = {
  title: string;
  description: string;
  event_date: string;
  category: string;
  tags: string;
};
