export type Role = "clerk" | "admin";
export type Session = { username: string; name: string; role: Role; unit: string; token: string; exp: number };

const ROLE_LABELS: Record<Role, string> = { clerk: "Kargüzar", admin: "Admin" };
export const roleLabel = (role: Role) => ROLE_LABELS[role] ?? role;

export function isValidSession(s: Session): boolean {
  return !!s.username && !!s.name && s.role in ROLE_LABELS && (s.role === "admin" || !!s.unit) && !!s.token && !isExpired(s);
}

export const isExpired = (s: Session, now = Date.now()) => !(s.exp * 1000 > now);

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
  if (cached && isExpired(cached)) cached = null;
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
