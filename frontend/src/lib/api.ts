import type { Role, Session } from "./session";

export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export const WS_URL = API.replace(/^http/, "ws") + "/ws";

export type DeptRef = { id: number; name: string; color: string };
export type Executor = { id: number; name: string; title: string };
export type Department = DeptRef & {
  code?: string | null;
  description: string;
  keywords: string;
  head: string;
  is_active: boolean;
  month_count: number;
  executors: Executor[];
};
export type Score = { department: string; share: number; color: string };
export type Decision = {
  department: DeptRef | null;
  confidence: number;
  scores: Score[];
  votes: string[];
  source?: "classifier" | "llm" | null;
  evidence: string[];
  derkenar_draft: string | null;
  model_name: string;
  latency_ms: number;
};
export type AssignmentT = {
  department: DeptRef;
  executor: Executor | null;
  derkenar_text: string;
  decided_by: "ai" | "user";
  decided_at: string;
};
export type Status = "processing" | "pending_review" | "routed" | "sent";
export type Doc = {
  id: number;
  intake_number: string;
  source: string;
  title: string;
  doc_type: string | null;
  sender: string | null;
  outgoing_number: string | null;
  doc_date: string | null;
  deadline: string | null;
  summary: string | null;
  urgency: string | null;
  received_at: string;
  status: Status;
  processing_step: string | null;
  error: string | null;
  is_sample: boolean;
  original_filename: string | null;
  has_file: boolean;
  file_url?: string | null;
  decision: Decision | null;
  assignment: AssignmentT | null;
  corrected: boolean;
  text?: string;
  events?: { time: string; actor: string; text: string }[];
};
export type Stats = {
  today: number;
  yesterday: number;
  overdue: number;
  corrected_pairs: { from: string; to: string; count: number }[];
  auto_routed_today: number;
  pending: number;
  urgent_pending: number;
  period_total: number;
  auto_share: number | null;
  human_accuracy: number | null;
  avg_latency_ms: number | null;
  by_day: { date: string; ai?: number; human?: number; open?: number }[];
  near_deadline: Doc[];
};
export type LogEvent = { id: number; document_id: number; intake_number: string; title: string | null; time: string; actor: string; text: string };
export type User = { id: number; username: string; name: string; role: Role; unit: string; is_active: boolean };
export type UserIn = { username: string; name: string; role: Role; unit: string; password: string };
export type UserPatch = Partial<Omit<UserIn, "username"> & { is_active: boolean }>;
export type ExecutorIn = { id?: number; name: string; title: string };
export type DepartmentIn = Partial<Pick<Department, "name" | "description" | "keywords" | "head" | "color" | "is_active">> & { executors?: ExecutorIn[] };
export type Thresholds = { classifier_threshold: number | null; llm_threshold: number | null };
export type Workflow = { auto_routing: boolean; always_review: string[]; ai_fields: boolean; chat_enabled: boolean };
export type AppSettings = Thresholds & Workflow & { model_name: string; defaults: Thresholds };
export type Health = { api: boolean; ollama: boolean; model: string; model_available: boolean };
export type Filter = {
  department: string | null;
  urgency: string | null;
  status: string | null;
  doc_type: string | null;
  sender_contains: string | null;
  text: string | null;
};
export type ParsedSearch = { filter: Filter; chips: string[]; ai: boolean };

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export const OFFLINE = "Serverə qoşulmaq olmadı. Bir az sonra yenidən cəhd edin.";

let auth: { token: () => string | null; onExpired: () => void } = { token: () => null, onExpired: () => {} };
export const configureAuth = (next: typeof auth) => { auth = next; };
export const authToken = () => auth.token();

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const token = auth.token();
  const headers = new Headers(init?.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let r: Response;
  try {
    r = await fetch(API + path, { ...init, headers });
  } catch {
    throw new ApiError(0, OFFLINE);
  }
  if (r.status === 401 && token) auth.onExpired();
  if (!r.ok) {
    let msg = `Xəta ${r.status}`;
    try {
      const j = await r.json();
      if (j.detail) msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {}
    throw new ApiError(r.status, msg);
  }
  if (r.status === 204 || r.headers?.get("content-length") === "0") return undefined as T;
  return r.json() as Promise<T>;
}

export const MAX_UPLOAD_MB = 10;
export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
export const TOO_BIG = `Fayl ${MAX_UPLOAD_MB} MB-dan böyük ola bilməz.`;
export const tooBig = (f: { size: number }) => f.size > MAX_UPLOAD_BYTES;

export const NOT_SUPPORTED = "Server bu əməliyyatı hələ dəstəkləmir. Bir az sonra yenidən cəhd edin.";
const ALREADY_DONE = "Sənəd artıq oxunub, dayandırmaq mümkün deyil.";

async function stopOrDiscard<T>(path: string, init: RequestInit): Promise<T> {
  try {
    return await req<T>(path, init);
  } catch (e) {
    if (e instanceof ApiError && e.status === 405) throw new ApiError(405, NOT_SUPPORTED);
    if (e instanceof ApiError && e.status === 409) throw new ApiError(409, ALREADY_DONE);
    if (e instanceof ApiError && e.status === 413) throw new ApiError(413, TOO_BIG);
    throw e;
  }
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  login: (username: string, password: string) => req<Session>("/auth/login", json({ username, password })),
  documents: (params: Record<string, string | undefined>) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) if (v) qs.set(k, v);
    return req<Doc[]>(`/documents?${qs}`);
  },
  document: (id: number) => req<Doc>(`/documents/${id}`),
  fileUrl: (d: { file_url?: string | null }) => (d.file_url ? API + d.file_url : ""),
  upload: (fd: FormData) => req<{ id: number; intake_number: string }>("/documents", { method: "POST", body: fd })
    .catch((e) => { throw e instanceof ApiError && e.status === 413 ? new ApiError(413, TOO_BIG) : e; }),
  approve: (id: number, body: { department_id: number; executor_id: number | null; derkenar_text: string }) =>
    req<Doc>(`/documents/${id}/approve`, json(body)),
  bulkApprove: (ids: number[]) => req<{ approved: number[] }>("/documents/bulk-approve", json({ ids })),
  reopen: (id: number) => req<Doc>(`/documents/${id}/reopen`, json({})),
  cancel: (id: number) => stopOrDiscard<Doc | undefined>(`/documents/${id}/cancel`, json({})),
  discard: (id: number) => stopOrDiscard<unknown>(`/documents/${id}`, { method: "DELETE" }),
  reprocess: (id: number) => req<{ ok: boolean }>(`/documents/${id}/reprocess`, json({})),
  fetchEmail: () => req<{ messages: number; documents: number; skipped: number }>("/documents/fetch-email", json({})),
  derkenar: (id: number, department_id: number, executor_id: number | null) =>
    req<{ derkenar_text: string }>(`/documents/${id}/derkenar`, json({ department_id, executor_id })),
  departments: () => req<Department[]>("/departments"),
  stats: (period = "7d") => req<Stats>(`/stats?period=${period}`),
  log: (limit = 100) => req<LogEvent[]>(`/admin/log?limit=${limit}`),
  settings: () => req<AppSettings>("/settings"),
  saveSettings: (body: Partial<Thresholds & Workflow>) => req<AppSettings>("/settings", { ...json(body), method: "PUT" }),
  updateDepartment: (id: number, body: DepartmentIn) =>
    req<Department>(`/departments/${id}`, { ...json(body), method: "PATCH" }),
  createDepartment: (body: DepartmentIn & { name: string }) => req<Department>("/departments", json(body)),
  users: () => req<User[]>("/admin/users"),
  createUser: (body: UserIn) => req<User>("/admin/users", json(body)),
  updateUser: (id: number, body: UserPatch) => req<User>(`/admin/users/${id}`, { ...json(body), method: "PATCH" }),
  health: () => req<Health>("/health"),
  parseSearch: (query: string) => req<ParsedSearch>("/search/parse", json({ query })),
};

export const STEP_LABEL: Record<string, string> = {
  queued: "Növbə gözləyir",
  ocr: "Mətn oxunur",
  extract: "Əsas məlumatlar tapılır",
  classify: "Uyğun şöbə seçilir",
  derkenar: "Tapşırıq mətni yazılır",
};
export const STEPS = ["ocr", "classify", "extract", "derkenar"];

const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"];
const WEEKDAYS = ["bazar", "bazar ertəsi", "çərşənbə axşamı", "çərşənbə", "cümə axşamı", "cümə", "şənbə"];

export function fmtLongDate(d: Date): string {
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}, ${WEEKDAYS[d.getDay()]}`;
}

const pad = (n: number) => String(n).padStart(2, "0");

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (m) return `${m[3]}.${m[2]}.${m[1]}`;
  const d = new Date(iso);
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`;
}

export function fmtClock(iso: string): string {
  const d = new Date(iso);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function fmtTime(iso: string): string {
  const d = new Date(iso);
  if (d.toDateString() === new Date().toDateString()) return fmtClock(iso);
  return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}`;
}

export function currentDept(d: Doc): DeptRef | null {
  return d.assignment?.department ?? d.decision?.department ?? null;
}

export type ChatSource = { n: number; document: string; title: string; section: string; excerpt: string; url?: string };
export type ChatAnswer = { answer: string; found: boolean; sources: ChatSource[]; model: string };

export const CHAT_OFFLINE = "Çatbot hazırda əlçatan deyil. Bir az sonra yenidən yoxlayın.";
export const CHAT_TIMEOUT_MS = 35_000;

export async function chatEnabled(): Promise<boolean> {
  try {
    const r = await fetch(API + "/chat/status");
    return r.ok ? ((await r.json()) as { enabled: boolean }).enabled : true;
  } catch {
    return true;
  }
}

export async function askChatbot(question: string, signal?: AbortSignal): Promise<ChatAnswer> {
  const timeout = AbortSignal.timeout(CHAT_TIMEOUT_MS);
  let r: Response;
  try {
    r = await fetch(API + "/chat", { ...json({ question }), signal: signal ? AbortSignal.any([signal, timeout]) : timeout });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error(CHAT_OFFLINE);
  }
  if (!r.ok) {
    let msg = CHAT_OFFLINE;
    try {
      const j = await r.json();
      if (typeof j.detail === "string" && r.status !== 404) msg = j.detail;
    } catch {}
    throw new Error(msg);
  }
  return r.json() as Promise<ChatAnswer>;
}
