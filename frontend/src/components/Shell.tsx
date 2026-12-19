"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api, configureAuth, currentDept, type Health, type ParsedSearch, type Stats } from "@/lib/api";
import { useLive } from "@/lib/live";
import { initials, readSession, roleLabel, saveSession, subscribeSession } from "@/lib/session";
import { CommandPalette } from "./CommandPalette";
import { Glide } from "./Glide";
import { Icon } from "./Icon";
import { LogoMark } from "./Logo";

configureAuth({ token: () => readSession()?.token ?? null, onExpired: () => saveSession(null) });

export type Toast = {
  id: number;
  kind: "ok" | "info" | "warn";
  title: string;
  text?: string;
  action?: { label: string; run: () => void };
  href?: string;
  ttl: number;
};

type ShellCtx = {
  search: ParsedSearch | null;
  setSearch: (s: ParsedSearch | null) => void;
  stats: Stats | null;
  refreshStats: () => void;
  health: Health | null;
  notify: (t: Omit<Toast, "id" | "ttl"> & { ttl?: number }) => void;
};
const Ctx = createContext<ShellCtx | null>(null);
export const useShell = () => useContext(Ctx)!;

const NAV = [
  { href: "/", label: "Gələn sənədlər", icon: "inbox" },
  { href: "/upload", label: "Yeni sənəd", icon: "upload" },
  { href: "/admin", label: "Admin paneli", icon: "grid", adminOnly: true },
];

const themeListeners = new Set<() => void>();
const subscribeTheme = (cb: () => void) => { themeListeners.add(cb); return () => themeListeners.delete(cb); };
const getTheme = () => (document.documentElement.dataset.theme === "dark" ? "dark" : "light");
function setTheme(t: "light" | "dark") {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("theme", t); } catch {}
  themeListeners.forEach((cb) => cb());
}

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [search, setSearchState] = useState<ParsedSearch | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [palette, setPalette] = useState(false);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);
  const theme = useSyncExternalStore(subscribeTheme, getTheme, () => "light");
  const session = useSyncExternalStore(subscribeSession, readSession, () => undefined);
  const open = path.startsWith("/send") || path.startsWith("/login") || path.startsWith("/lms");

  useEffect(() => {
    if (session === null && !open) router.replace("/login");
  }, [session, open, router]);

  useEffect(() => {
    if (!session) return;
    const t = setTimeout(() => saveSession(null), Math.min(session.exp * 1000 - Date.now(), 2 ** 31 - 1));
    return () => clearTimeout(t);
  }, [session]);

  const signedIn = !!session;
  const refreshStats = useCallback(() => { if (signedIn) api.stats().then(setStats).catch(() => {}); }, [signedIn]);

  const dismiss = useCallback((id: number) => setToasts((ts) => ts.filter((t) => t.id !== id)), []);
  const notify = useCallback<ShellCtx["notify"]>((t) => {
    const id = nextId.current++;
    const ttl = t.ttl ?? 6000;
    setToasts((ts) => [...ts.slice(-3), { ...t, id, ttl }]);
    setTimeout(() => dismiss(id), ttl);
  }, [dismiss]);

  useEffect(() => {
    refreshStats();
    const check = () => api.health().then(setHealth).catch(() => setHealth({ api: false, ollama: false, model: "", model_available: false }));
    check();
    const t = setInterval(check, 15000);
    return () => clearInterval(t);
  }, [refreshStats]);

  useLive((e) => {
    if (e.type !== "processing_step" && e.type !== "processing_data") refreshStats();
    if (e.type === "document_received") {
      notify({ kind: "info", title: "Yeni sənəd gəldi", text: e.document.title, href: `/documents/${e.document.id}` });
    } else if (e.type === "document_routed") {
      const d = e.document;
      const dept = currentDept(d);
      if (d.status === "routed" && dept) notify({ kind: "ok", title: `AI avtomatik göndərdi → ${dept.name}`, text: d.title, href: `/documents/${d.id}` });
      else if (d.decision && dept) notify({ kind: "info", title: `AI təklif hazırladı: ${dept.name}`, text: d.title, href: `/documents/${d.id}` });
      else notify({ kind: "warn", title: "AI oxuya bilmədi — özünüz seçin", text: d.title, href: `/documents/${d.id}` });
    }
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const setSearch = (s: ParsedSearch | null) => {
    setSearchState(s);
    if (s && path !== "/") router.push("/");
  };

  let banner: string | null = null;
  if (health && !health.api) banner = "Proqramın serveri işləmir. Texniki işçiyə müraciət edin.";
  else if (health && !health.ollama) banner = "AI köməkçi hazırda işləmir — şöbəni özünüz seçə bilərsiniz.";
  else if (health && !health.model_available) banner = `AI modeli yüklənməyib (${health.model}) — şöbəni özünüz seçə bilərsiniz.`;

  if (path.startsWith("/lms")) return <>{children}</>;
  if (open) return <main className="student">{children}</main>;
  if (!session) return <Ctx.Provider value={{ search, setSearch, stats, refreshStats, health, notify }}><div className="app" hidden>{children}</div></Ctx.Provider>;

  return (
    <Ctx.Provider value={{ search, setSearch, stats, refreshStats, health, notify }}>
      <div className="app">
        <aside className="side">
          <Link href="/" className="logo" aria-label="Sənəd Yönləndir — ana səhifə">
            <LogoMark size={40} tone="natural" />
            <span className="logo-text">
              <b>Sənəd Yönləndir</b>
              <span>Bakı Dövlət Universiteti</span>
            </span>
          </Link>
          <button className="search-btn" onClick={() => setPalette(true)} aria-label="Sənəd axtar">
            <Icon name="search" size={15} />
            <span>Axtar…</span>
            <kbd>Ctrl K</kbd>
          </button>
          <Glide active={path} className="sidenav" aria-label="Əsas menyu">
            {NAV.filter((n) => !n.adminOnly || session.role === "admin").map((n) => {
              const on = path === n.href || (n.href === "/" && path.startsWith("/documents/"));
              return (
                <Link key={n.href} href={n.href} className={on ? "active" : ""} aria-current={on ? "page" : undefined} data-glide-on={on || undefined}>
                  <Icon name={n.icon} size={17} />
                  <span className="nav-text">{n.label}</span>
                  {n.href === "/" && stats && stats.pending > 0 && <span className="count">{stats.pending}</span>}
                </Link>
              );
            })}
          </Glide>
          <div className="side-foot">
            <div className="avatar" title={session.name}>{initials(session.name)}</div>
            <div className="side-user">
              <b className="trunc">{session.name}</b>
              <span className="trunc">{session.unit ? `${roleLabel(session.role)} · ${session.unit}` : roleLabel(session.role)}</span>
            </div>
            <button className="icon-btn" onClick={() => saveSession(null)} aria-label="Çıxış" title="Çıxış">
              <Icon name="arrow-left" size={16} />
            </button>
            <button className="icon-btn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={theme === "dark" ? "Açıq rejim" : "Tünd rejim"} title={theme === "dark" ? "Açıq rejim" : "Tünd rejim"}>
              <Icon name={theme === "dark" ? "sun" : "moon"} size={16} />
            </button>
          </div>
        </aside>
        <div className="main-col">
          {banner && (
            <div className="notice" role="status">
              <Icon name="alert" size={15} />{banner}
            </div>
          )}
          <main className="container">{children}</main>
        </div>
      </div>

      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="toast-item" role="status">
            <span className={`toast-icon ${t.kind === "ok" ? "ok" : ""}`} style={t.kind === "warn" ? { background: "var(--warning-soft)", color: "var(--warning)" } : undefined}>
              <Icon name={t.kind === "ok" ? "check" : t.kind === "warn" ? "alert" : "bell"} size={16} width={t.kind === "ok" ? 3 : 2} />
            </span>
            <div className="toast-text">
              <b>{t.title}</b>
              {t.text && <span>{t.text}</span>}
              <div style={{ display: "flex", gap: 14, marginTop: t.action || t.href ? 6 : 0 }}>
                {t.action && <button className="link-btn" onClick={() => { t.action!.run(); dismiss(t.id); }}>{t.action.label}</button>}
                {t.href && <Link href={t.href} className="link-btn" onClick={() => dismiss(t.id)}>Aç</Link>}
              </div>
            </div>
            <button className="toast-close" aria-label="Bağla" onClick={() => dismiss(t.id)}><Icon name="x" size={14} /></button>
            {t.action && <span className="toast-timer" style={{ animationDuration: `${t.ttl}ms` }} />}
          </div>
        ))}
      </div>
      {palette && <CommandPalette onClose={() => setPalette(false)} onApply={(s) => { setSearch(s); setPalette(false); }} />}
    </Ctx.Provider>
  );
}
