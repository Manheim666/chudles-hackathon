"use client";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { Glide } from "@/components/Glide";
import { Icon } from "@/components/Icon";
import { useShell } from "@/components/Shell";
import { ListSkeleton } from "@/components/Skeleton";
import { api, fmtDate, fmtClock, type AppSettings, type Department, type Thresholds, type Workflow, type ExecutorIn, type LogEvent, type Stats, type User } from "@/lib/api";
import { useLive } from "@/lib/live";
import { readSession, roleLabel, subscribeSession, type Role } from "@/lib/session";
import { countdown, deptIcon, ink, tint } from "@/lib/ui";

type Tab = "settings" | "departments" | "users" | "log" | "analytics";
const TABS: [Tab, string][] = [["analytics", "Analiz"], ["settings", "Tənzimləmələr"], ["departments", "Şöbələr"], ["users", "İstifadəçilər"], ["log", "Jurnal"]];
const isTab = (x: string): x is Tab => TABS.some(([k]) => k === x);

const subscribeHash = (cb: () => void) => {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
};

export default function AdminPage() {
  const hash = useSyncExternalStore(subscribeHash, () => location.hash.slice(1), () => "");
  const session = useSyncExternalStore(subscribeSession, readSession, () => null);
  const tab: Tab = isTab(hash) ? hash : "analytics";
  const setTab = (t: Tab) => {
    history.replaceState(null, "", `#${t}`);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  };
  if (session?.role !== "admin") {
    return (
      <div className="page">
        <div className="card empty" role="alert"><strong>Bu səhifə yalnız admin üçündür</strong>Kargüzar hesabı ilə admin panelinə daxil olmaq olmaz.</div>
      </div>
    );
  }
  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1 className="h1">Admin paneli</h1>
          <p className="lead">AI tənzimləmələri, şöbələr, istifadəçilər, əməliyyat jurnalı və analiz.</p>
        </div>
      </header>
      <div className="toolbar">
        <Glide active={tab} className="seg" role="tablist">
          {TABS.map(([k, label]) => (
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)} data-glide-on={tab === k || undefined}>{label}</button>
          ))}
        </Glide>
      </div>
      {tab === "settings" && <SettingsTab />}
      {tab === "departments" && <DepartmentsTab />}
      {tab === "users" && <UsersTab />}
      {tab === "log" && <LogTab />}
      {tab === "analytics" && <AnalyticsTab />}
    </div>
  );
}

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return createPortal(
    <div className="overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h2 className="h2">{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Bağla" title="Bağla"><Icon name="x" size={16} /></button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

const THRESHOLD_FIELDS: [keyof Thresholds, string, number][] = [
  ["classifier_threshold", "Təsnifatçı (TF-IDF + LR)", 50],
  ["llm_threshold", "LLM (gemma4)", 99],
];
const WORKFLOW_SWITCHES: ["auto_routing" | "ai_fields" | "chat_enabled", string, string][] = [
  ["auto_routing", "Avtomatik yönləndirmə", "Söndürüləndə hər sənəd kargüzarın yoxlamasına düşür, AI yalnız şöbə təklif edir."],
  ["ai_fields", "Sahələr və dərkənar AI ilə", "Söndürüləndə göndərən, tarix və xülasə çıxarılmır, dərkənar şablondan yazılır. Şöbə seçiminə təsir etmir."],
  ["chat_enabled", "LMS çatbotu", "Söndürüləndə tələbə portalında çatbot görünmür."],
];
const MIN_PERCENT = 50;
const MAX_PERCENT = 99;
const toPercent = (v: number) => Math.round(v * 100);
const defaultOf = (s: AppSettings, key: keyof Thresholds, fallback: number) =>
  s.defaults[key] == null ? fallback : toPercent(s.defaults[key]!);
const currentOf = (s: AppSettings, key: keyof Thresholds, fallback: number) =>
  s[key] == null ? defaultOf(s, key, fallback) : toPercent(s[key]!);
const formFrom = (s: AppSettings) =>
  Object.fromEntries(THRESHOLD_FIELDS.map(([k, , fallback]) => [k, currentOf(s, k, fallback)])) as Record<keyof Thresholds, number>;

function SettingsTab() {
  const { health, notify } = useShell();
  const [s, setS] = useState<AppSettings | null>(null);
  const [form, setForm] = useState<Record<keyof Thresholds, number>>({ classifier_threshold: 50, llm_threshold: 99 });
  const [saving, setSaving] = useState(false);
  const load = (next: AppSettings) => {
    setS(next);
    setForm(formFrom(next));
  };
  useEffect(() => {
    api.settings().then((next) => { setS(next); setForm(formFrom(next)); }).catch(() => setS(null));
  }, []);

  const changed = s !== null && THRESHOLD_FIELDS.some(([k, , fallback]) => form[k] !== currentOf(s, k, fallback));
  const [depts, setDepts] = useState<Department[]>([]);
  useEffect(() => { api.departments().then(setDepts).catch(() => setDepts([])); }, []);
  const save = async (body: Partial<Thresholds & Workflow>) => {
    const before = s;
    if (before) setS({ ...before, ...body });
    setSaving(true);
    try {
      load(await api.saveSettings(body));
      notify({ kind: "ok", title: "Saxlanıldı", text: "Yeni daxil olan sənədlərə tətbiq olunacaq." });
    } catch (e) {
      if (before) setS(before);
      notify({ kind: "warn", title: "Saxlanmadı", text: (e as Error).message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="admin-grid">
      <section className="card admin-card">
        <div className="label">Avtomatik yönləndirmə eşikləri</div>
        <p className="muted" style={{ margin: 0, fontSize: 13.5 }}>Əminlik eşikdən aşağı olanda sənəd növbəti pilləyə keçir: təsnifatçıdan LLM-ə, LLM-dən kargüzarın yoxlama növbəsinə. Eşik yüksək olduqca yoxlamaya daha çox sənəd düşür, aşağı olduqca daha çox sənəd özü gedir, amma səhv ehtimalı artır. Dəyişiklik yeni sənədlərə tətbiq olunur.</p>
        {s && (
          <form style={{ marginTop: 16, display: "grid", gap: 18 }}
            onSubmit={(e) => { e.preventDefault(); void save({ classifier_threshold: form.classifier_threshold / 100, llm_threshold: form.llm_threshold / 100 }); }}>
            {THRESHOLD_FIELDS.map(([key, title, fallback]) => (
              <label key={key} className="st-field">
                <span style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
                  {title}
                  <output style={{ fontWeight: 600, fontVariantNumeric: "tabular-nums", color: "var(--primary)" }}>{form[key]}%</output>
                </span>
                <input type="range" min={MIN_PERCENT} max={MAX_PERCENT} step={1} value={form[key]} style={{ width: "100%", accentColor: "var(--primary)" }}
                  aria-valuetext={`${form[key]}%`} onChange={(e) => setForm((f) => ({ ...f, [key]: Number(e.target.value) }))} />
                <span className="field-note" style={{ justifyContent: "space-between" }}>
                  <span>{MIN_PERCENT}%</span><span>Standart: {defaultOf(s, key, fallback)}%</span><span>{MAX_PERCENT}%</span>
                </span>
              </label>
            ))}
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button className="btn btn-primary" type="submit" disabled={saving || !changed}>Saxla</button>
              <button className="btn btn-ghost" type="button" disabled={saving || (s.classifier_threshold === null && s.llm_threshold === null)}
                onClick={() => void save({ classifier_threshold: null, llm_threshold: null })}>Standarta qaytar</button>
            </div>
          </form>
        )}
      </section>
      {s && (
        <section className="card admin-card">
          <div className="label">İş axını</div>
          <div style={{ display: "grid", gap: 14, marginTop: 4 }}>
            {WORKFLOW_SWITCHES.map(([key, title, note]) => (
              <label key={key} style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "2px 10px", cursor: "pointer" }}>
                <input type="checkbox" className="cbx" style={{ marginTop: 3 }} checked={s[key]} disabled={saving}
                  onChange={(e) => void save({ [key]: e.target.checked })} />
                <span style={{ fontWeight: 500, fontSize: 14 }}>{title}</span>
                <span />
                <span className="muted" style={{ fontSize: 13 }}>{note}</span>
              </label>
            ))}
            <fieldset style={{ border: 0, padding: 0, margin: 0 }} disabled={saving || !s.auto_routing}>
              <legend style={{ fontWeight: 500, fontSize: 14, padding: 0 }}>Həmişə yoxlanılan şöbələr</legend>
              <p className="muted" style={{ margin: "2px 0 8px", fontSize: 13 }}>Bu şöbələrin sənədləri AI əmin olsa belə kargüzarın yoxlamasına düşür.</p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 18px" }}>
                {depts.filter((d) => d.code && d.is_active).map((d) => (
                  <label key={d.id} style={{ display: "inline-flex", alignItems: "center", gap: 8, fontSize: 13.5, cursor: "pointer" }}>
                    <input type="checkbox" className="cbx" checked={s.always_review.includes(d.code!)}
                      onChange={(e) => void save({ always_review: e.target.checked ? [...s.always_review, d.code!] : s.always_review.filter((c) => c !== d.code) })} />
                    {d.name}
                  </label>
                ))}
              </div>
            </fieldset>
          </div>
        </section>
      )}
      <section className="card admin-card">
        <div className="label">AI vəziyyəti</div>
        <dl className="admin-dl">
          <dt>Server</dt><dd><Dot ok={health?.api} />{health?.api ? "işləyir" : "əlçatan deyil"}</dd>
          <dt>Ollama</dt><dd><Dot ok={health?.ollama} />{health?.ollama ? "işləyir" : "işləmir"}</dd>
          <dt>Model</dt><dd><Dot ok={health?.model_available} />{s?.model_name ?? health?.model ?? "—"}</dd>
        </dl>
      </section>
    </div>
  );
}

const Dot = ({ ok }: { ok: boolean | undefined }) => (
  <span className="dot" style={{ background: ok === undefined ? "var(--ink-3)" : ok ? "var(--success)" : "var(--danger)", marginRight: 8 }} />
);

function DepartmentsTab() {
  const { notify } = useShell();
  const [depts, setDepts] = useState<Department[] | null>(null);
  const [editing, setEditing] = useState<Department | "new" | null>(null);
  useEffect(() => { api.departments().then(setDepts).catch(() => setDepts([])); }, []);

  const replace = (u: Department) => setDepts((ds) => (ds?.some((x) => x.id === u.id) ? ds.map((x) => (x.id === u.id ? u : x)) : [...(ds ?? []), u]));
  const toggle = async (d: Department) => {
    try {
      replace(await api.updateDepartment(d.id, { is_active: !d.is_active }));
    } catch (e) {
      notify({ kind: "warn", title: "Dəyişmədi", text: (e as Error).message });
    }
  };

  return (
    <>
      <div className="toolbar">
        <button className="btn btn-primary" onClick={() => setEditing("new")}><Icon name="grid" size={16} />Yeni şöbə</button>
      </div>
      <section className="card">
        <div className="table-wrap">
          <table className="tbl">
            <thead><tr><th scope="col" style={{ width: "28%" }}>Şöbə</th><th scope="col" style={{ width: "18%" }}>Rəhbər</th><th scope="col">İcraçılar</th><th scope="col" className="col-num">30 gün</th><th scope="col" className="col-check">Aktiv</th><th scope="col" className="col-act"><span className="sr-only">Əməliyyat</span></th></tr></thead>
            <tbody>
              {depts?.map((d) => (
                <tr key={d.id} style={{ cursor: "pointer", opacity: d.is_active ? 1 : 0.55 }} onClick={() => setEditing(d)}>
                  <td>
                    <span className="dept">
                      <span className="dept-icon" style={{ background: tint(d.color), color: ink(d.color) }}><Icon name={deptIcon(d.name)} size={15} /></span>
                      {d.name}
                    </span>
                  </td>
                  <td data-label="Rəhbər">{d.head || "—"}</td>
                  <td data-label="İcraçılar" className="muted">{d.executors.map((e) => e.name).join(", ") || "—"}</td>
                  <td data-label="30 gün" className="col-num">{d.month_count}</td>
                  <td data-label="Aktiv" className="col-check" onClick={(e) => e.stopPropagation()}><input type="checkbox" className="cbx" checked={d.is_active} onChange={() => toggle(d)} aria-label={`${d.name} aktivdir`} /></td>
                  <td className="col-act"><button className="btn btn-ghost btn-sm" onClick={(e) => { e.stopPropagation(); setEditing(d); }}>Redaktə</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {depts?.length === 0 && <div className="empty"><strong>Şöbə yoxdur</strong>Yeni şöbə əlavə edin.</div>}
        {!depts && <ListSkeleton label="Şöbələr yüklənir…" />}
      </section>
      {editing && (
        <DepartmentEditor
          dept={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(d) => { replace(d); setEditing(null); notify({ kind: "ok", title: `${d.name} saxlanıldı` }); }}
        />
      )}
    </>
  );
}

const DEPT_COLORS = ["#1E5A9C", "#A8326A", "#5B3FA0", "#0F6E75", "#2F7030", "#A04A12", "#7A5A12", "#B42318", "#0E7490", "#64748B"];

function DepartmentEditor({ dept, onClose, onSaved }: { dept: Department | null; onClose: () => void; onSaved: (d: Department) => void }) {
  const [name, setName] = useState(dept?.name ?? "");
  const [head, setHead] = useState(dept?.head ?? "");
  const [color, setColor] = useState(dept?.color ?? "#64748B");
  const [description, setDescription] = useState(dept?.description ?? "");
  const [keywords, setKeywords] = useState(dept?.keywords ?? "");
  const [executors, setExecutors] = useState<ExecutorIn[]>(dept?.executors.map((e) => ({ ...e })) ?? []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const setExecutor = (i: number, patch: Partial<ExecutorIn>) => setExecutors((xs) => xs.map((x, j) => (j === i ? { ...x, ...patch } : x)));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = executors.filter((x) => x.name.trim());
    if (name.trim().length < 2) { setError("Şöbənin adını yazın"); return; }
    if (cleaned.some((x) => x.name.trim().length < 2)) { setError("İcraçının adı ən azı 2 hərf olmalıdır"); return; }
    setBusy(true);
    setError("");
    const body = { name: name.trim(), head: head.trim(), color, description, keywords, executors: cleaned };
    try {
      onSaved(dept ? await api.updateDepartment(dept.id, body) : await api.createDepartment(body));
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <Modal title={dept ? `${dept.name} — redaktə` : "Yeni şöbə"} onClose={onClose}>
      <form className="modal-form" onSubmit={save} noValidate>
        <label className="st-field">Ad
          <input className="st-inp" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </label>
        {dept?.code && (
          <label className="st-field">Kod <span className="field-note">taxonomy.yaml-dan gəlir, dəyişdirilmir</span>
            <input className="st-inp" value={dept.code} readOnly aria-readonly="true" style={{ color: "var(--ink-3)", cursor: "default" }} />
          </label>
        )}
        <fieldset className="st-field modal-fieldset">
          <legend>Rəng</legend>
          <div className="swatches" role="radiogroup" aria-label="Rəng">
            {(DEPT_COLORS.includes(color) ? DEPT_COLORS : [...DEPT_COLORS, color]).map((c) => (
              <button key={c} type="button" role="radio" aria-checked={c === color} aria-label={c} className={`swatch${c === color ? " on" : ""}`} style={{ background: c }} onClick={() => setColor(c)}>
                {c === color && <Icon name="check" size={14} width={3} />}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="st-field">Rəhbər
          <input className="st-inp" value={head} onChange={(e) => setHead(e.target.value)} />
        </label>
        <fieldset className="st-field modal-fieldset">
          <legend>İcraçılar</legend>
          {executors.map((x, i) => (
            <div key={x.id ?? `new-${i}`} className="modal-row">
              <input className="st-inp" style={{ flex: 2 }} value={x.name} onChange={(e) => setExecutor(i, { name: e.target.value })} placeholder="Ad Soyad" aria-label={`İcraçı ${i + 1}, ad`} />
              <input className="st-inp" style={{ flex: 1 }} value={x.title} onChange={(e) => setExecutor(i, { title: e.target.value })} placeholder="Vəzifə" aria-label={`İcraçı ${i + 1}, vəzifə`} />
              <button type="button" className="icon-btn" onClick={() => setExecutors((xs) => xs.filter((_, j) => j !== i))} aria-label={`${x.name || "İcraçını"} sil`} title="Sil"><Icon name="x" size={15} /></button>
            </div>
          ))}
          <button type="button" className="btn btn-ghost btn-sm" style={{ alignSelf: "flex-start" }} onClick={() => setExecutors((xs) => [...xs, { name: "", title: "" }])}>+ İcraçı əlavə et</button>
        </fieldset>
        <label className="st-field">Təsvir <span className="field-note">AI şöbəni seçəndə bu mətni oxuyur</span>
          <textarea className="st-inp modal-textarea" value={description} onChange={(e) => setDescription(e.target.value)} rows={3} />
        </label>
        <label className="st-field">Açar sözlər <span className="field-note">vergüllə ayırın</span>
          <input className="st-inp" value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </label>
        {error && <span className="st-err" role="alert">{error}</span>}
        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Ləğv et</button>
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saxlanılır…" : "Saxla"}</button>
        </div>
      </form>
    </Modal>
  );
}

function UsersTab() {
  const { notify } = useShell();
  const [users, setUsers] = useState<User[] | null>(null);
  const [failed, setFailed] = useState("");
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const [departments, setDepartments] = useState<string[]>([]);
  const me = readSession()?.username;
  useEffect(() => {
    api.users().then(setUsers).catch((e) => { setFailed((e as Error).message); setUsers([]); });
    api.departments().then((ds) => setDepartments(ds.filter((d) => d.is_active).map((d) => d.name))).catch(() => {});
  }, []);

  const replace = (u: User) => setUsers((xs) => (xs?.some((x) => x.id === u.id) ? xs.map((x) => (x.id === u.id ? u : x)) : [...(xs ?? []), u]));
  const toggle = async (u: User) => {
    try {
      replace(await api.updateUser(u.id, { is_active: !u.is_active }));
    } catch (e) {
      notify({ kind: "warn", title: "Dəyişmədi", text: (e as Error).message });
    }
  };

  return (
    <>
      <div className="toolbar">
        <button className="btn btn-primary" onClick={() => setEditing("new")}><Icon name="users" size={16} />Yeni istifadəçi</button>
      </div>
      {failed && <div className="warn-box" role="alert">{failed}</div>}
      <section className="card">
        <div className="table-wrap">
          <table className="tbl">
            <thead><tr><th scope="col" style={{ width: "18%" }}>İstifadəçi adı</th><th scope="col" style={{ width: "22%" }}>Ad</th><th scope="col" style={{ width: "14%" }}>Rol</th><th scope="col">Şöbə</th><th scope="col" className="col-check">Aktiv</th><th scope="col" className="col-act"><span className="sr-only">Əməliyyat</span></th></tr></thead>
            <tbody>
              {users?.map((u) => (
                <tr key={u.id} style={{ cursor: "pointer", opacity: u.is_active ? 1 : 0.55 }} onClick={() => setEditing(u)}>
                  <td><b>{u.username}</b>{u.username === me && <span className="muted"> (siz)</span>}</td>
                  <td data-label="Ad">{u.name}</td>
                  <td data-label="Rol">{roleLabel(u.role)}</td>
                  <td data-label="Şöbə" className="muted">{u.unit || "—"}</td>
                  <td data-label="Aktiv" className="col-check" onClick={(e) => e.stopPropagation()}><input type="checkbox" className="cbx" checked={u.is_active} disabled={u.username === me} onChange={() => toggle(u)} aria-label={`${u.username} aktivdir`} /></td>
                  <td className="col-act"><button className="btn btn-ghost btn-sm" onClick={(e) => { e.stopPropagation(); setEditing(u); }}>Redaktə</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!users && <ListSkeleton label="İstifadəçilər yüklənir…" />}
      </section>
      {editing && (
        <UserEditor
          user={editing === "new" ? null : editing}
          isMe={editing !== "new" && editing.username === me}
          departments={departments}
          onClose={() => setEditing(null)}
          onSaved={(u) => { replace(u); setEditing(null); notify({ kind: "ok", title: `${u.username} saxlanıldı` }); }}
        />
      )}
    </>
  );
}

function UserEditor({ user, isMe, departments, onClose, onSaved }: { user: User | null; isMe: boolean; departments: string[]; onClose: () => void; onSaved: (u: User) => void }) {
  const [username, setUsername] = useState(user?.username ?? "");
  const [name, setName] = useState(user?.name ?? "");
  const [role, setRole] = useState<Role>(user?.role ?? "clerk");
  const [unit, setUnit] = useState(user?.unit ?? "");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user && !/^[a-zA-Z0-9._-]{3,}$/.test(username.trim())) { setError("İstifadəçi adı ən azı 3 simvol: hərf, rəqəm, nöqtə, tire"); return; }
    if (name.trim().length < 2) { setError("Adı yazın"); return; }
    if (role === "clerk" && !unit) { setError("Kargüzar üçün şöbə seçin"); return; }
    if ((!user || password) && password.length < 4) { setError("Şifrə ən azı 4 simvol olmalıdır"); return; }
    setBusy(true);
    setError("");
    try {
      onSaved(user
        ? await api.updateUser(user.id, { name, role, unit, ...(password ? { password } : {}) })
        : await api.createUser({ username: username.trim(), name, role, unit, password }));
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <Modal title={user ? `${user.username} — redaktə` : "Yeni istifadəçi"} onClose={onClose}>
      <form className="modal-form" onSubmit={save} noValidate>
        <label className="st-field">İstifadəçi adı
          <input className="st-inp" value={username} onChange={(e) => setUsername(e.target.value)} disabled={!!user} autoFocus={!user} autoCapitalize="none" spellCheck={false} />
        </label>
        <label className="st-field">Ad Soyad
          <input className="st-inp" value={name} onChange={(e) => setName(e.target.value)} autoFocus={!!user} />
        </label>
        <div className="modal-row">
          <label className="st-field" style={{ flex: 1 }}>Rol
            <select className="st-inp" value={role} onChange={(e) => setRole(e.target.value as Role)} disabled={isMe}>
              <option value="clerk">{roleLabel("clerk")}</option>
              <option value="admin">{roleLabel("admin")}</option>
            </select>
          </label>
          {role === "clerk" && (
            <label className="st-field" style={{ flex: 2 }}>Şöbə
              <select className="st-inp" value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="" disabled>Şöbə seçin</option>
                {(unit && !departments.includes(unit) ? [unit, ...departments] : departments).map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </label>
          )}
        </div>
        <label className="st-field">{user ? "Yeni şifrə" : "Şifrə"} {user && <span className="field-note">boş saxlasanız dəyişmir</span>}
          <input className="st-inp" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </label>
        {error && <span className="st-err" role="alert">{error}</span>}
        <div className="modal-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Ləğv et</button>
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saxlanılır…" : "Saxla"}</button>
        </div>
      </form>
    </Modal>
  );
}

type Period = "today" | "7d" | "all";
const PERIODS: [Period, string][] = [["today", "Bu gün"], ["7d", "Son 7 gün"], ["all", "Hamısı"]];
const LOG_PAGE_SIZE = 30;
const periodStart = (p: Period) => (p === "all" ? 0 : p === "today" ? new Date().setHours(0, 0, 0, 0) : Date.now() - 7 * 86400000);

function LogTab() {
  const [rows, setRows] = useState<LogEvent[] | null>(null);
  const [q, setQ] = useState("");
  const [actor, setActor] = useState("");
  const [period, setPeriodState] = useState<Period>("all");
  const [since, setSince] = useState(0);
  const [page, setPage] = useState(0);
  const setPeriod = (p: Period) => {
    setPage(0);
    setPeriodState(p);
    setSince(periodStart(p));
  };
  const load = useCallback(() => { api.log(500).then(setRows).catch(() => setRows([])); }, []);
  useEffect(() => { load(); }, [load]);
  useLive((e) => { if (e.type !== "processing_data" && e.type !== "processing_step") load(); });

  const actors = useMemo(() => [...new Set((rows ?? []).map((r) => r.actor))].sort(), [rows]);
  const needle = q.trim().toLowerCase();
  const shown = (rows ?? []).filter((r) =>
    (!needle || `${r.intake_number} ${r.title} ${r.actor} ${r.text}`.toLowerCase().includes(needle))
    && (!actor || r.actor === actor)
    && (!since || new Date(r.time).getTime() >= since));
  const filtered = !!(needle || actor || period !== "all");
  const pages = Math.max(1, Math.ceil(shown.length / LOG_PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const pageRows = shown.slice(current * LOG_PAGE_SIZE, (current + 1) * LOG_PAGE_SIZE);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable], [role=dialog]")) return;
      const next = e.key === "ArrowLeft" ? current - 1 : e.key === "ArrowRight" ? current + 1 : -1;
      if (next < 0 || next >= pages) return;
      e.preventDefault();
      setPage(next);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [current, pages]);

  return (
    <section className="card">
      <div className="log-filters">
        <input className="input" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder="Jurnalda axtar: nömrə, istifadəçi, mətn…" aria-label="Jurnalda axtar" style={{ flex: "1 1 240px", maxWidth: 360 }} />
        <Glide active={period} className="seg" role="group" aria-label="Dövr">
          {PERIODS.map(([k, label]) => <button key={k} className={period === k ? "on" : ""} aria-pressed={period === k} onClick={() => setPeriod(k)} data-glide-on={period === k || undefined}>{label}</button>)}
        </Glide>
        <select className="input" value={actor} onChange={(e) => { setActor(e.target.value); setPage(0); }} aria-label="İcra edən">
          <option value="">Hamı</option>
          {actors.map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
        {filtered && <button className="btn btn-ghost btn-sm" onClick={() => { setQ(""); setActor(""); setPeriod("all"); }}>Təmizlə</button>}
        {rows && <span className="muted" style={{ marginLeft: "auto", fontSize: 13 }}>{shown.length} qeyd</span>}
      </div>
      <div className="table-wrap">
        <table className="tbl">
          <thead><tr><th scope="col" style={{ width: 140 }}>Vaxt</th><th scope="col" style={{ width: 110 }}>İcra edən</th><th scope="col">Əməliyyat</th><th scope="col" style={{ width: "32%" }}>Sənəd</th></tr></thead>
          <tbody>
            {pageRows.map((r) => (
              <tr key={r.id} style={{ cursor: "default" }}>
                <td className="muted" style={{ fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>{fmtDate(r.time)} {fmtClock(r.time)}</td>
                <td data-label="İcra edən">{r.actor === "AI" ? <span className="status"><Icon name="spark" size={14} />AI</span> : r.actor}</td>
                <td>{r.text}</td>
                <td data-label="Sənəd"><Link href={`/documents/${r.document_id}`} className="trunc log-doc" title={r.title ?? ""}>{r.intake_number} · {r.title ?? "Adsız"}</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows && shown.length === 0 && <div className="empty">{filtered ? "Heç nə tapılmadı" : "Jurnal boşdur"}</div>}
      {pages > 1 && (
        <nav className="pager log-pager" aria-label="Jurnal səhifələri">
          <span className="muted">{current * LOG_PAGE_SIZE + 1}–{current * LOG_PAGE_SIZE + pageRows.length} / {shown.length}</span>
          <button className="icon-btn" disabled={current === 0} onClick={() => setPage(current - 1)} aria-label="Əvvəlki səhifə" title="Əvvəlki səhifə">
            <Icon name="chevron" size={16} width={2.25} />
          </button>
          <span style={{ fontVariantNumeric: "tabular-nums" }}>{current + 1} / {pages}</span>
          <button className="icon-btn" disabled={current === pages - 1} onClick={() => setPage(current + 1)} aria-label="Növbəti səhifə" title="Növbəti səhifə">
            <Icon name="chevron" size={16} width={2.25} />
          </button>
        </nav>
      )}
      {!rows && <ListSkeleton label="Jurnal yüklənir…" />}
    </section>
  );
}

function AnalyticsTab() {
  const [period, setPeriod] = useState<"7d" | "30d">("30d");
  const [stats, setStats] = useState<Stats | null>(null);
  const [failed, setFailed] = useState(false);
  const [depts, setDepts] = useState<Department[]>([]);
  useEffect(() => {
    api.stats(period).then((s) => { setStats(s); setFailed(false); }).catch(() => setFailed(true));
  }, [period]);
  useEffect(() => { api.departments().then(setDepts).catch(() => {}); }, []);

  const pct = (x: number | null | undefined) => (x === null || x === undefined ? "—" : `${Math.round(x * 100)}%`);
  const [asTable, setAsTable] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const dayMax = Math.max(1, ...(stats?.by_day ?? []).map((b) => (b.ai ?? 0) + (b.human ?? 0) + (b.open ?? 0)));
  const deptMax = Math.max(1, ...depts.map((d) => d.month_count));

  return (
    <>
      <div className="toolbar">
        <Glide active={period} className="seg" role="tablist">
          {(["7d", "30d"] as const).map((p) => (
            <button key={p} role="tab" aria-selected={period === p} className={period === p ? "on" : ""} onClick={() => setPeriod(p)} data-glide-on={period === p || undefined}>{p === "7d" ? "Son 7 gün" : "Son 30 gün"}</button>
          ))}
        </Glide>
      </div>
      {failed && <div className="warn-box" role="alert">Statistika serverdən gəlmədi. Server işə düşəndən sonra səhifəni yeniləyin.</div>}
      <div className="kpis kpis-5">
        <div className="kpi"><span className="kpi-label">Daxil olan</span><span className="kpi-value">{stats?.period_total ?? "—"}</span><span className="kpi-sub">seçilmiş dövrdə</span></div>
        <div className="kpi kpi-ok"><span className="kpi-label">Avtomatik pay</span><span className="kpi-value">{pct(stats?.auto_share)}</span><span className="kpi-sub">yoxlamasız göndərilən</span></div>
        <div className="kpi kpi-warn"><span className="kpi-label">Yoxlamaya düşən</span><span className="kpi-value">{pct(stats?.auto_share === null || stats?.auto_share === undefined ? null : 1 - stats.auto_share)}</span><span className="kpi-sub">kargüzarın baxdığı pay</span></div>
        <div className="kpi"><span className="kpi-label">AI dəqiqliyi</span><span className="kpi-value">{pct(stats?.human_accuracy)}</span><span className="kpi-sub">kargüzarın təsdiqinə görə</span></div>
        <div className="kpi"><span className="kpi-label">Orta emal vaxtı</span><span className="kpi-value">{stats?.avg_latency_ms ? `${(stats.avg_latency_ms / 1000).toFixed(1)} s` : "—"}</span><span className="kpi-sub">{stats?.avg_latency_ms ? "bir sənəd üçün" : "AI hələ sənəd emal etməyib"}</span></div>
      </div>

      <div className="admin-grid">
        <section className="card admin-card">
          <div className="chart-head">
            <div className="label">Gündəlik axın</div>
            <button className="link-btn" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>{asTable ? "Qrafik" : "Cədvəl"}</button>
          </div>
          <div className="legend"><span><i style={{ background: "var(--success)" }} />AI göndərib</span><span><i style={{ background: "var(--primary)" }} />İnsan göndərib</span><span><i style={{ background: "var(--surface-3)" }} />Açıq</span></div>
          {stats && stats.by_day.length === 0 ? <span className="muted">Bu dövrdə sənəd yoxdur.</span> : asTable ? (
            <table className="day-table">
              <thead><tr><th>Tarix</th><th>AI</th><th>İnsan</th><th>Açıq</th><th>Cəmi</th></tr></thead>
              <tbody>
                {(stats?.by_day ?? []).map((b) => (
                  <tr key={b.date}><td>{fmtDate(b.date)}</td><td>{b.ai ?? 0}</td><td>{b.human ?? 0}</td><td>{b.open ?? 0}</td><td><b>{(b.ai ?? 0) + (b.human ?? 0) + (b.open ?? 0)}</b></td></tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="daybars" onMouseLeave={() => setHover(null)}>
              {(stats?.by_day ?? []).map((b) => {
                const total = (b.ai ?? 0) + (b.human ?? 0) + (b.open ?? 0);
                const label = `${fmtDate(b.date)}: AI ${b.ai ?? 0}, insan ${b.human ?? 0}, açıq ${b.open ?? 0}, cəmi ${total}`;
                return (
                  <div key={b.date} className="daybar" tabIndex={0} aria-label={label}
                    onMouseEnter={() => setHover(b.date)} onFocus={() => setHover(b.date)} onBlur={() => setHover(null)}>
                    {hover === b.date && (
                      <div className="day-tip" role="tooltip">
                        <b>{fmtDate(b.date)} · {total}</b>
                        <span><i style={{ background: "var(--success)" }} />AI {b.ai ?? 0}</span>
                        <span><i style={{ background: "var(--primary)" }} />İnsan {b.human ?? 0}</span>
                        <span><i style={{ background: "var(--surface-3)" }} />Açıq {b.open ?? 0}</span>
                      </div>
                    )}
                    <div className="daybar-stack" style={{ height: `${(total / dayMax) * 100}%` }}>
                      <span style={{ flex: b.open ?? 0, background: "var(--surface-3)" }} />
                      <span style={{ flex: b.human ?? 0, background: "var(--primary)" }} />
                      <span style={{ flex: b.ai ?? 0, background: "var(--success)" }} />
                    </div>
                    <span className="daybar-x">{b.date.slice(8)}</span>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        <section className="card admin-card">
          <div className="label">Şöbələr üzrə yük (30 gün)</div>
          <div className="hbars">
            {depts.filter((d) => d.is_active).sort((a, b) => b.month_count - a.month_count).map((d) => (
              <div key={d.id} className="hbar">
                <span className="trunc">{d.name}</span>
                <span className="hbar-track"><span style={{ width: `${(d.month_count / deptMax) * 100}%`, background: ink(d.color) }} /></span>
                <b>{d.month_count}</b>
              </div>
            ))}
          </div>
        </section>

        <section className="card admin-card">
          <div className="label">Son tarixi keçən və yaxınlaşan</div>
          {stats?.near_deadline.length ? (
            <ul className="recent">
              {stats.near_deadline.map((d) => {
                const cd = countdown(d.deadline!);
                return (
                  <li key={d.id}>
                    <Link href={`/documents/${d.id}`}>
                      <span className="trunc">{d.intake_number} · {d.title}</span>
                      <span className={`cd cd-${cd.level}`}><span className="cd-main">{cd.main}</span></span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          ) : <p className="muted" style={{ margin: 0, fontSize: 13 }}>{stats ? "Növbəti 3 gündə son tarixi olan açıq sənəd yoxdur." : "Yüklənir…"}</p>}
        </section>

        <section className="card admin-card">
          <div className="label">Ən çox düzəldilən şöbə cütləri</div>
          {stats?.corrected_pairs.length ? (
            <ul className="recent">
              {stats.corrected_pairs.map((p) => (
                <li key={`${p.from}-${p.to}`} style={{ display: "flex", justifyContent: "space-between", gap: 10, padding: "8px 0" }}>
                  <span>{p.from} <span className="muted">→</span> {p.to}</span><b>{p.count}</b>
                </li>
              ))}
            </ul>
          ) : <p className="muted" style={{ margin: 0, fontSize: 13 }}>Hələ düzəliş olmayıb.</p>}
        </section>
      </div>
    </>
  );
}
