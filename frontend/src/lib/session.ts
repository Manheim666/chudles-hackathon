export type Role = "clerk" | "department" | "admin";
export type Session = { name: string; role: Role; unit: string };
export type Credentials = Session & { password: string };
export type LoginErrors = Partial<Record<keyof Credentials, string>>;
export const MIN_PASSWORD = 6;

export const ROLES: { id: Role; label: string; hint: string }[] = [
  { id: "clerk", label: "Kargüzar", hint: "Fakültəyə və ya şöbəyə gələn sənədləri qəbul edir, qeydiyyata alır və yönləndirir." },
  { id: "department", label: "Şöbə əməkdaşı", hint: "Öz şöbəsinə yönləndirilmiş sənədləri görür və icra edir." },
  { id: "admin", label: "Admin", hint: "Şöbələri, avtomatik yönləndirmə həddini və jurnalı idarə edir." },
];

export const roleLabel = (role: Role) => ROLES.find((r) => r.id === role)?.label ?? role;

export function checkLogin(s: Session): LoginErrors {
  const errors: LoginErrors = {};
  if (s.name.trim().split(/\s+/).filter(Boolean).length < 2) errors.name = "Ad və soyadı yazın";
  if (!ROLES.some((r) => r.id === s.role)) errors.role = "Rolu seçin";
  if (s.role !== "admin" && !s.unit.trim()) errors.unit = s.role === "department" ? "Şöbəni seçin" : "Fakültəni və ya şöbəni seçin";
  return errors;
}

export function checkCredentials(c: Credentials): LoginErrors {
  const errors = checkLogin(c);
  if (c.password.length < MIN_PASSWORD) errors.password = `Şifrə ən azı ${MIN_PASSWORD} simvol olmalıdır`;
  return errors;
}

export function normalize(s: Session): Session {
  return { name: s.name.trim().replace(/\s+/g, " "), role: s.role, unit: s.role === "admin" ? "" : s.unit.trim() };
}

export function initials(name: string): string {
  return name.trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toLocaleUpperCase("az") ?? "").join("");
}

export function parseSession(raw: string | null): Session | null {
  if (!raw) return null;
  try {
    const s = JSON.parse(raw) as Session;
    return Object.keys(checkLogin(s)).length ? null : s;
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
    if (s) localStorage.setItem(KEY, JSON.stringify(normalize(s)));
    else localStorage.removeItem(KEY);
  } catch {}
  listeners.forEach((cb) => cb());
}
