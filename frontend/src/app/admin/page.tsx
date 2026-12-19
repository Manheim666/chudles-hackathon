"use client";
import Link from "next/link";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { Glide } from "@/components/Glide";
import { Icon } from "@/components/Icon";
import { useShell } from "@/components/Shell";
import { api, fmtDate, fmtClock, type AppSettings, type Department, type LogEvent, type Stats } from "@/lib/api";
import { useLive } from "@/lib/live";
import { readSession, subscribeSession } from "@/lib/session";
import { countdown, deptIcon, ink, tint } from "@/lib/ui";

type Tab = "settings" | "departments" | "log" | "analytics";
const TABS: [Tab, string][] = [["settings", "Tənzimləmələr"], ["departments", "Şöbələr"], ["log", "Jurnal"], ["analytics", "Analiz"]];

export default function AdminPage() {
  const [tab, setTab] = useState<Tab>("settings");
  const session = useSyncExternalStore(subscribeSession, readSession, () => null);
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
          <p className="lead">AI tənzimləmələri, şöbələr, əməliyyat jurnalı və analiz.</p>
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
      {tab === "log" && <LogTab />}
      {tab === "analytics" && <AnalyticsTab />}
    </div>
  );
}

function SettingsTab() {
  const { health, notify } = useShell();
  const [s, setS] = useState<AppSettings | null>(null);
  const [value, setValue] = useState(80);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  useEffect(() => {
    api.settings().then((x) => { setS(x); setValue(x.auto_route_threshold); }).catch((e) => setLoadError((e as Error).message));
  }, []);

  const save = async () => {
    setBusy(true);
    try {
      const x = await api.saveSettings(value);
      setS(x);
      notify({ kind: "ok", title: `Hədd ${x.auto_route_threshold}% olaraq saxlanıldı` });
    } catch (e) {
      notify({ kind: "warn", title: "Saxlanmadı", text: (e as Error).message });
    } finally { setBusy(false); }
  };

  return (
    <div className="admin-grid">
      <section className="card admin-card">
        <div className="label">Avtomatik yönləndirmə həddi</div>
        <p className="muted" style={{ margin: 0, fontSize: 13.5 }}>AI-ın əminliyi bu həddən yuxarı olduqda sənəd yoxlamasız şöbəyə göndərilir. Qalanları yoxlama növbəsinə düşür.</p>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <input type="range" min={50} max={100} step={5} value={value} disabled={!s} onChange={(e) => setValue(+e.target.value)} aria-label="Hədd, faizlə" style={{ flex: 1 }} />
          <b style={{ fontSize: 22, minWidth: 56, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{s ? `${value}%` : "—"}</b>
        </div>
        {loadError && <div className="warn-box" role="alert">Hədd yüklənmədi: {loadError}</div>}
        <button className="btn btn-primary" style={{ alignSelf: "flex-start" }} disabled={busy || !s || value === s.auto_route_threshold} onClick={save}>
          {busy ? "Saxlanılır…" : "Saxla"}
        </button>
      </section>
      <section className="card admin-card">
        <div className="label">AI vəziyyəti</div>
        <dl className="admin-dl">
          <dt>Server</dt><dd><Dot ok={health?.api} />{health?.api ? "işləyir" : "əlçatan deyil"}</dd>
          <dt>Ollama</dt><dd><Dot ok={health?.ollama} />{health?.ollama ? "işləyir" : "işləmir"}</dd>
          <dt>Model</dt><dd><Dot ok={health?.model_available} />{s?.model_name ?? health?.model ?? "—"}</dd>
          <dt>Səsvermə sayı (k)</dt><dd>{s?.votes_k ?? "—"}</dd>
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
  useEffect(() => { api.departments().then(setDepts).catch(() => setDepts([])); }, []);

  const toggle = async (d: Department) => {
    try {
      const u = await api.updateDepartment(d.id, { is_active: !d.is_active });
      setDepts((ds) => ds?.map((x) => (x.id === u.id ? u : x)) ?? null);
    } catch (e) {
      notify({ kind: "warn", title: "Dəyişmədi", text: (e as Error).message });
    }
  };

  return (
    <section className="card">
      <div className="table-wrap">
        <table className="tbl">
          <thead><tr><th scope="col">Şöbə</th><th scope="col">Rəhbər</th><th scope="col">İcraçılar</th><th scope="col">30 gün</th><th scope="col">Aktiv</th></tr></thead>
          <tbody>
            {depts?.map((d) => (
              <tr key={d.id} style={{ cursor: "default", opacity: d.is_active ? 1 : 0.55 }}>
                <td>
                  <span className="dept">
                    <span className="dept-icon" style={{ background: tint(d.color), color: ink(d.color) }}><Icon name={deptIcon(d.name)} size={15} /></span>
                    {d.name}
                  </span>
                </td>
                <td>{d.head || "—"}</td>
                <td className="muted">{d.executors.map((e) => e.name).join(", ") || "—"}</td>
                <td style={{ fontVariantNumeric: "tabular-nums" }}>{d.month_count}</td>
                <td><input type="checkbox" className="cbx" checked={d.is_active} onChange={() => toggle(d)} aria-label={`${d.name} aktivdir`} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {depts?.length === 0 && <div className="empty">Şöbə yoxdur.</div>}
    </section>
  );
}

function LogTab() {
  const [rows, setRows] = useState<LogEvent[] | null>(null);
  const [q, setQ] = useState("");
  const load = useCallback(() => { api.log(200).then(setRows).catch(() => setRows([])); }, []);
  useEffect(() => { load(); }, [load]);
  useLive((e) => { if (e.type !== "processing_data" && e.type !== "processing_step") load(); });

  const needle = q.trim().toLowerCase();
  const shown = (rows ?? []).filter((r) => !needle || `${r.intake_number} ${r.title} ${r.actor} ${r.text}`.toLowerCase().includes(needle));

  return (
    <section className="card">
      <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--line)" }}>
        <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Jurnalda axtar: nömrə, istifadəçi, mətn…" aria-label="Jurnalda axtar" style={{ width: "100%", maxWidth: 360 }} />
      </div>
      <div className="table-wrap">
        <table className="tbl">
          <thead><tr><th scope="col" style={{ width: 140 }}>Vaxt</th><th scope="col" style={{ width: 110 }}>İcra edən</th><th scope="col">Əməliyyat</th><th scope="col" style={{ width: "32%" }}>Sənəd</th></tr></thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.id} style={{ cursor: "default" }}>
                <td className="muted" style={{ fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>{fmtDate(r.time)} {fmtClock(r.time)}</td>
                <td>{r.actor === "AI" ? <span className="status"><Icon name="spark" size={14} />AI</span> : r.actor}</td>
                <td>{r.text}</td>
                <td><Link href={`/documents/${r.document_id}`} className="trunc" style={{ display: "block", maxWidth: 320 }} title={r.title ?? ""}>{r.intake_number} · {r.title ?? "Adsız"}</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows && shown.length === 0 && <div className="empty">{needle ? "Heç nə tapılmadı" : "Jurnal boşdur"}</div>}
      {!rows && <div className="empty">Yüklənir…</div>}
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
        <div className="kpi"><span className="kpi-label">Orta emal vaxtı</span><span className="kpi-value">{stats?.avg_latency_ms ? `${(stats.avg_latency_ms / 1000).toFixed(1)} s` : "—"}</span><span className="kpi-sub">bir sənəd üçün</span></div>
      </div>

      <div className="admin-grid">
        <section className="card admin-card">
          <div className="label">Gündəlik axın</div>
          <div className="legend"><span><i style={{ background: "var(--success)" }} />AI göndərib</span><span><i style={{ background: "var(--primary)" }} />İnsan göndərib</span><span><i style={{ background: "var(--surface-3)" }} />Açıq</span></div>
          <div className="daybars">
            {(stats?.by_day ?? []).map((b) => (
              <div key={b.date} className="daybar" title={`${fmtDate(b.date)}: AI ${b.ai ?? 0}, insan ${b.human ?? 0}, açıq ${b.open ?? 0}`}>
                <div className="daybar-stack" style={{ height: `${(((b.ai ?? 0) + (b.human ?? 0) + (b.open ?? 0)) / dayMax) * 100}%` }}>
                  <span style={{ flex: b.open ?? 0, background: "var(--surface-3)" }} />
                  <span style={{ flex: b.human ?? 0, background: "var(--primary)" }} />
                  <span style={{ flex: b.ai ?? 0, background: "var(--success)" }} />
                </div>
                <span className="daybar-x">{b.date.slice(8)}</span>
              </div>
            ))}
            {stats && stats.by_day.length === 0 && <span className="muted">Bu dövrdə sənəd yoxdur.</span>}
          </div>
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
