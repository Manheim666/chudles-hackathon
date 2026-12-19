export type Role = "clerk" | "admin";
export type Session = { username: string; name: string; role: Role; unit: string };
type Account = Session & { password: string };

const DEMO_ACCOUNTS: Account[] = [
  { username: "admin", password: "admin123", name: "Sistem Admini", role: "admin", unit: "" },
  { username: "umumi", password: "umumi123", name: "Kargüzar Ümumi", role: "clerk", unit: "Ümumi şöbə" },
  { username: "filologiya", password: "filol123", name: "Kargüzar Filologiya", role: "clerk", unit: "Filologiya fakültəsi" },
  { username: "mexriyaz", password: "mexri123", name: "Kargüzar Mexanika", role: "clerk", unit: "Mexanika-riyaziyyat fakültəsi" },
  { username: "maliyye", password: "maliy123", name: "Kargüzar Maliyyə", role: "clerk", unit: "Maliyyə" },
  { username: "telebe", password: "teleb123", name: "Kargüzar Tələbə", role: "clerk", unit: "Tələbə işləri" },
];

const ROLE_LABELS: Record<Role, string> = { clerk: "Kargüzar", admin: "Admin" };
export const roleLabel = (role: Role) => ROLE_LABELS[role] ?? role;

export function isValidSession(s: Session): boolean {
  return !!s.username && !!s.name && s.role in ROLE_LABELS && (s.role === "admin" || !!s.unit);
}

export function login(username: string, password: string): Session | null {
  const account = DEMO_ACCOUNTS.find((a) => a.username === username.trim().toLowerCase() && a.password === password);
  if (!account) return null;
  return { username: account.username, name: account.name, role: account.role, unit: account.unit };
}

export function initials(name: string): string {
  return name.trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toLocaleUpperCase("az") ?? "").join("");
}

export function parseSession(raw: string | null): Session | null {
  if (!raw) return null;
  try {
    const s = JSON.parse(raw) as Session;
    return isValidSession(s) ? s : null;
  } catch {
    return null;
  }
}

const KEY = "session";
const listeners = new Set<() => void>();
let cachedRaw: string | null | undefined;
let cached: Session | null = null;

export function readSession(): Session | null {
  let raw: string | null = null;
  try { raw = localStorage.getItem(KEY); } catch {}
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    cached = parseSession(raw);
  }
  return cached;
}

export function subscribeSession(cb: () => void) {
  listeners.add(cb);
  return () => { listeners.delete(cb); };
}

export function saveSession(s: Session | null) {
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch {}
  listeners.forEach((cb) => cb());
}
