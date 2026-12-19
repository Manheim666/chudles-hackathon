"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Glide } from "@/components/Glide";
import { Icon } from "@/components/Icon";
import { RunControls } from "@/components/RunControls";
import { ListSkeleton } from "@/components/Skeleton";
import { useShell } from "@/components/Shell";
import { Today } from "@/components/Today";
import { api, currentDept, STEP_LABEL, type Department, type Doc, type Stats } from "@/lib/api";
import { useLive } from "@/lib/live";
import { DEADLINE_PRESETS, EMPTY_FILTER, filterDocs, isFiltering, type DeadlinePreset, type DocFilter } from "@/lib/docfilter";
import { byDeadlineThenConfidence } from "@/lib/queue";
import { confidenceText, countdown, deptIcon, fileKind, ink, tint } from "@/lib/ui";

type Tab = "all" | "review" | "done";
type SortKey = "received" | "deadline";
const TABS: [Tab, string][] = [["review", "Gözləyənlər"], ["done", "Göndərilənlər"], ["all", "Hamısı"]];

const approvable = (d: Doc) => d.status === "pending_review" && !!d.decision?.department;
const senderOf = (d: Doc) => (d.sender && d.sender !== "null" ? d.sender : d.original_filename ?? "—");

const FILTER_KEY = "inbox-filter";
function readFilter(): DocFilter {
  try {
    const raw = sessionStorage.getItem(FILTER_KEY);
    return raw ? { ...EMPTY_FILTER, ...JSON.parse(raw) } : EMPTY_FILTER;
  } catch {
    return EMPTY_FILTER;
  }
}

export default function InboxPage() {
  const router = useRouter();
  const { search, setSearch, stats, notify, refreshStats } = useShell();
  const [tab, setTab] = useState<Tab>("review");
  const [urgentOnly, setUrgentOnly] = useState(false);
  const [deptFilter, setDeptFilter] = useState<string | null>(null);
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [error, setError] = useState("");
  const [steps, setSteps] = useState<Record<number, string>>({});
  const [sort, setSort] = useState<SortKey>("deadline");
  const [departments, setDepartments] = useState<Department[]>([]);
  const [cursor, setCursor] = useState(-1);
  const [leaving, setLeaving] = useState<Set<number>>(new Set());
  const [fresh, setFresh] = useState<Set<number>>(new Set());
  const [picked, setSelected] = useState<Set<number>>(new Set());
  const [bulkBusy, setBulkBusy] = useState(false);
  const [mailBusy, setMailBusy] = useState(false);
  const [filter, setFilter] = useState<DocFilter>(EMPTY_FILTER);
  const [filterReady, setFilterReady] = useState(false);
  const filtering = isFiltering(filter);
  const reloadTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const params = useMemo(() => {
    const f = search?.filter;
    return {
      tab,
      urgency: urgentOnly ? "Təcili" : f?.urgency ?? undefined,
      department: f?.department ?? undefined,
      status: f?.status ?? undefined,
      doc_type: f?.doc_type ?? undefined,
      sender_contains: f?.sender_contains ?? undefined,
      q: f?.text ?? undefined,
    };
  }, [tab, urgentOnly, search]);

  const latestLoad = useRef(0);
  const load = useCallback(() => {
    const n = ++latestLoad.current;
    api.documents(params)
      .then((d) => { if (n === latestLoad.current) { setDocs(d); setError(""); } })
      .catch((e) => { if (n === latestLoad.current) setError((e as Error).message); });
  }, [params]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const saved = readFilter();
    const id = requestAnimationFrame(() => { setFilter(saved); setFilterReady(true); });
    return () => cancelAnimationFrame(id);
  }, []);
  useEffect(() => {
    if (!filterReady) return;
    try { sessionStorage.setItem(FILTER_KEY, JSON.stringify(filter)); } catch {}
  }, [filter, filterReady]);
  const patchFilter = (p: Partial<DocFilter>) => { setFilter((f) => ({ ...f, ...p })); setCursor(-1); };
  useEffect(() => { api.departments().then(setDepartments).catch(() => {}); }, []);

  useLive((e) => {
    if (e.type === "processing_data") return;
    if (e.type === "processing_step") setSteps((s) => ({ ...s, [e.document_id]: e.step }));
    if (e.type === "document_received") {
      const id = e.document.id;
      setFresh((s) => new Set(s).add(id));
      setTimeout(() => setFresh((s) => { const n = new Set(s); n.delete(id); return n; }), 2600);
    }
    if (reloadTimer.current) clearTimeout(reloadTimer.current);
    reloadTimer.current = setTimeout(load, 250);
  });

  const deptCounts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const d of docs ?? []) {
      const name = currentDept(d)?.name;
      if (name) c[name] = (c[name] ?? 0) + 1;
    }
    return c;
  }, [docs]);

  const rows = useMemo(() => {
    if (!docs) return docs;
    const byDept = deptFilter ? docs.filter((d) => currentDept(d)?.name === deptFilter) : docs;
    const list = filterDocs(byDept, filter);
    if (sort === "received") return list;
    return [...list].sort(byDeadlineThenConfidence);
  }, [docs, sort, deptFilter, filter]);

  const selected = useMemo(() => {
    const ok = new Set((rows ?? []).filter(approvable).map((d) => d.id));
    return new Set([...picked].filter((id) => ok.has(id)));
  }, [picked, rows]);

  const open = useCallback((id: number) => router.push(`/documents/${id}`), [router]);

  const toggle = useCallback((id: number) => setSelected((s) => {
    const n = new Set(s);
    if (n.has(id)) n.delete(id); else n.add(id);
    return n;
  }), []);

  const quickApprove = async (d: Doc) => {
    const dep = d.decision?.department;
    if (!dep) return;
    const executor = departments.find((x) => x.id === dep.id)?.executors[0];
    setLeaving((s) => new Set(s).add(d.id));
    try {
      await api.approve(d.id, { department_id: dep.id, executor_id: executor?.id ?? null, derkenar_text: d.decision?.derkenar_draft ?? "" });
      notify({
        kind: "ok", title: `${dep.name} şöbəsinə göndərildi`, text: d.title, ttl: 7000,
        action: { label: "Geri qaytar", run: () => { api.reopen(d.id).then(load).catch(() => {}); } },
      });
      setTimeout(load, 350);
    } catch (e) {
      notify({ kind: "warn", title: "Göndərilmədi", text: (e as Error).message });
    } finally {
      setTimeout(() => setLeaving((s) => { const n = new Set(s); n.delete(d.id); return n; }), 400);
    }
  };

  const checkMail = async () => {
    setMailBusy(true);
    try {
      const r = await api.fetchEmail();
      notify(r.messages === 0
        ? { kind: "info", title: "Yeni məktub yoxdur" }
        : { kind: "ok", title: `${r.messages} məktubdan ${r.documents} sənəd əlavə olundu`, text: r.skipped ? `${r.skipped} məktubda sənəd tapılmadı` : undefined });
    } catch (e) {
      notify({ kind: "warn", title: "Poçt yoxlanmadı", text: (e as Error).message });
    } finally {
      setMailBusy(false);
    }
  };

  const bulkApprove = async () => {
    const ids = [...selected];
    if (!ids.length) return;
    setBulkBusy(true);
    setLeaving(new Set(ids));
    try {
      const r = await api.bulkApprove(ids);
      setSelected(new Set());
      notify({
        kind: "ok", title: `${r.approved.length} sənəd AI təklifi ilə göndərildi`, ttl: 8000,
        action: { label: "Geri qaytar", run: () => { Promise.all(r.approved.map((id) => api.reopen(id))).then(() => { load(); refreshStats(); }).catch(() => {}); } },
      });
      setTimeout(load, 350);
    } catch (e) {
      notify({ kind: "warn", title: "Göndərilmədi", text: (e as Error).message });
    } finally {
      setBulkBusy(false);
      setTimeout(() => setLeaving(new Set()), 400);
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, select, [role=dialog]") || e.ctrlKey || e.metaKey || e.altKey) return;
      const n = rows?.length ?? 0;
      if (!n) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        setCursor((c) => {
          const next = e.key === "ArrowDown" ? Math.min(c + 1, n - 1) : Math.max(c - 1, 0);
          document.querySelector(`[data-row="${next}"]`)?.scrollIntoView({ block: "nearest" });
          return next;
        });
      } else if (e.key === "Enter" && cursor >= 0 && cursor < n && t.tagName !== "BUTTON" && t.tagName !== "A") {
        open(rows![cursor].id);
      } else if (e.key.toLowerCase() === "x" && cursor >= 0 && cursor < n && approvable(rows![cursor])) {
        toggle(rows![cursor].id);
      } else if (e.key === "Escape" && selected.size) {
        setSelected(new Set());
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [rows, cursor, open, toggle, selected.size]);

  const selectable = (rows ?? []).filter(approvable);
  const allSelected = selectable.length > 0 && selectable.every((d) => selected.has(d.id));
  const someSelected = selected.size > 0 && !allSelected;
  const showSelect = tab !== "done" && selectable.length > 0;
  const showStatus = tab !== "review";
  const allSamples = !!docs?.length && docs.every((d) => d.is_sample);
  const narrowed = !!search || urgentOnly || !!deptFilter || filtering;
  const resetAll = () => { setFilter(EMPTY_FILTER); setDeptFilter(null); setUrgentOnly(false); setSearch(null); setCursor(-1); };
  const visibleDepts = departments.filter((d) => d.is_active && (deptCounts[d.name] || d.name === deptFilter));

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <div className="eyebrow"><Today /></div>
          <h1 className="h1">Gələn sənədlər</h1>
        </div>
        <div className="page-actions">
          <button className="btn" onClick={checkMail} disabled={mailBusy} aria-busy={mailBusy}>
            {mailBusy ? <span className="spinner" /> : <Icon name="mail" size={16} />}{mailBusy ? "Yoxlanılır…" : "Poçtu yoxla"}
          </button>
          <Link href="/upload" className="btn btn-primary"><Icon name="upload" size={16} />Yeni sənəd</Link>
        </div>
      </header>
      <Kpis stats={stats} />

      <div className="filters">
        <div className="toolbar">
          <Glide active={tab} className="seg" role="tablist">
            {TABS.map(([k, label]) => (
              <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => { setTab(k); setCursor(-1); setSelected(new Set()); }} data-glide-on={tab === k || undefined}>
                {label}
              </button>
            ))}
          </Glide>
          <button className={`filter-chip ${urgentOnly ? "on" : ""}`} aria-pressed={urgentOnly} onClick={() => setUrgentOnly(!urgentOnly)}>
            <span className="dot" />Yalnız təcili
          </button>
          {search && (
            <span className="search-chip">
              <Icon name="search" size={14} />
              {search.chips.join(" · ") || "Axtarış"}
              <button aria-label="Axtarışı sil" onClick={() => setSearch(null)}><Icon name="x" size={14} /></button>
            </span>
          )}
          <span className="toolbar-hint"><kbd>↑</kbd><kbd>↓</kbd> seç · <kbd>Enter</kbd> aç{showSelect && <> · <kbd>X</kbd> işarələ</>}</span>
        </div>

        <div className="docfilter" role="search" aria-label="Sənədləri süz">
          <label className="field-search">
            <Icon name="search" size={15} />
            <span className="sr-only">Sənəd adı, göndərən və ya DX nömrəsi</span>
            <input type="search" value={filter.q} onChange={(e) => patchFilter({ q: e.target.value })} placeholder="Sənəd adı, göndərən və ya DX nömrəsi" />
          </label>
          <label className="field-inline">
            <span className="field-cap">Son tarix</span>
            <select className="select" value={filter.preset} onChange={(e) => patchFilter({ preset: e.target.value as DeadlinePreset })}>
              {DEADLINE_PRESETS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          {filter.preset === "custom" && (
            <span className="date-range">
              <label className="field-inline">
                <span className="field-cap">Başlanğıc</span>
                <input type="date" className="select" value={filter.from} max={filter.to || undefined} onChange={(e) => patchFilter({ from: e.target.value })} />
              </label>
              <label className="field-inline">
                <span className="field-cap">Son</span>
                <input type="date" className="select" value={filter.to} min={filter.from || undefined} onChange={(e) => patchFilter({ to: e.target.value })} />
              </label>
            </span>
          )}
          <label className="field-inline sort-mobile">
            <span className="field-cap">Sıralama</span>
            <select className="select" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
              <option value="deadline">Son tarixə görə</option>
              <option value="received">Daxil olma vaxtına görə</option>
            </select>
          </label>
          {filtering && (
            <button className="btn btn-ghost btn-sm" onClick={() => patchFilter(EMPTY_FILTER)}><Icon name="x" size={14} />Təmizlə</button>
          )}
          {filtering && rows && <span className="filter-count" role="status">{rows.length} sənəd</span>}
        </div>

        {visibleDepts.length > 0 && (
          <div className="dept-filter" role="group" aria-label="Şöbəyə görə süz">
            <button className={`dchip ${deptFilter === null ? "on" : ""}`} aria-pressed={deptFilter === null} onClick={() => setDeptFilter(null)}>
              Bütün şöbələr<span className="dchip-n">{docs?.length ?? 0}</span>
            </button>
            {visibleDepts.map((d) => {
              const on = deptFilter === d.name;
              return (
                <button key={d.id} className={`dchip ${on ? "on" : ""}`} aria-pressed={on} onClick={() => { setDeptFilter(on ? null : d.name); setCursor(-1); }}
                  style={on ? { ["--dc" as string]: d.color } : undefined}>
                  <span className="dchip-icon" style={{ color: ink(d.color) }}><Icon name={deptIcon(d.name)} size={14} /></span>
                  {d.name}<span className="dchip-n">{deptCounts[d.name] ?? 0}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {allSamples && (
        <div className="sample-note"><Icon name="doc" size={15} />Bu siyahıdakı sənədlər sınaq üçün uydurulmuş nümunələrdir. AI təklifləri də nümunədir.</div>
      )}

      <section className="card" aria-label="Sənədlər">
        {selected.size > 0 && (
          <div className="bulkbar" role="region" aria-label="Seçilmiş sənədlər">
            <span><b>{selected.size}</b> sənəd seçildi</span>
            <button className="btn btn-primary btn-sm" disabled={bulkBusy} onClick={bulkApprove}>
              <Icon name="check" size={15} width={2.5} />{bulkBusy ? "Göndərilir…" : "AI təklifi ilə göndər"}
            </button>
            <button className="btn btn-ghost btn-sm" onClick={() => setSelected(new Set())}>Ləğv et</button>
          </div>
        )}
        {error && (
          <div className="empty" role="alert">
            <span className="empty-icon bad"><Icon name="alert" size={22} /></span>
            <strong>Siyahı açılmadı</strong>
            {error}
            <button className="btn btn-sm" onClick={load}>Yenidən yüklə</button>
          </div>
        )}
        {!error && rows && rows.length === 0 && tab === "review" && !narrowed && (
          <AllDone stats={stats} onShowSent={() => setTab("done")} />
        )}
        {!error && rows && rows.length === 0 && !(tab === "review" && !narrowed) && (
          <div className="empty">
            <span className="empty-icon"><Icon name={narrowed ? "search" : "inbox"} size={22} /></span>
            <strong>{narrowed ? "Heç nə tapılmadı" : "Hələ sənəd yoxdur"}</strong>
            {narrowed ? "Axtarış sözünü və ya tarixi dəyişin." : "Yeni məktub gələndə burada görünəcək."}
            {narrowed && <button className="btn btn-sm" onClick={resetAll}>Filtrləri sıfırla</button>}
          </div>
        )}
        {!error && rows && rows.length > 0 && (
          <div className="table-wrap handoff">
            {showSelect && (
              <label className="select-all-mobile">
                <input type="checkbox" className="cbx" checked={allSelected}
                  ref={(el) => { if (el) el.indeterminate = someSelected; }}
                  onChange={() => setSelected(allSelected ? new Set() : new Set(selectable.map((d) => d.id)))} />
                Hamısını seç
              </label>
            )}
            <table className={`tbl tbl-docs ${selected.size ? "has-bulkbar" : ""}`}>
              <thead>
                <tr>
                  {showSelect && (
                    <th scope="col" className="sel-col">
                      <input type="checkbox" className="cbx" aria-label="Hamısını seç" checked={allSelected}
                        ref={(el) => { if (el) el.indeterminate = someSelected; }}
                        onChange={() => setSelected(allSelected ? new Set() : new Set(selectable.map((d) => d.id)))} />
                    </th>
                  )}
                  <th scope="col"><button className={`th-sort ${sort === "received" ? "on" : ""}`} onClick={() => setSort("received")}>Sənəd{sort === "received" ? " ↓" : ""}</button></th>
                  <th scope="col" style={{ width: 170 }}>Şöbə</th>
                  <th scope="col" style={{ width: 112 }}><button className={`th-sort ${sort === "deadline" ? "on" : ""}`} onClick={() => setSort("deadline")}>Son tarix{sort === "deadline" ? " ↑" : ""}</button></th>
                  {showStatus && <th scope="col" style={{ width: 170 }}>Vəziyyət</th>}
                  <th scope="col" className="row-actions"><span className="sr-only">Əməliyyat</span></th>
                </tr>
              </thead>
              <tbody>
                {rows.map((d, i) => (
                  <Row key={d.id} d={d} index={i} step={steps[d.id] ?? d.processing_step ?? "queued"}
                    kbd={i === cursor} leaving={leaving.has(d.id)} fresh={fresh.has(d.id)}
                    showSelect={showSelect} showStatus={showStatus} showSampleTag={!allSamples}
                    selected={selected.has(d.id)} onToggle={() => toggle(d.id)}
                    onOpen={() => open(d.id)} onQuick={() => quickApprove(d)} onChanged={load} />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!rows && !error && <ListSkeleton />}
      </section>
    </div>
  );
}

function Row({ d, index, step, kbd, leaving, fresh, showSelect, showStatus, showSampleTag, selected, onToggle, onOpen, onQuick, onChanged }: {
  d: Doc; index: number; step: string; kbd: boolean; leaving: boolean; fresh: boolean;
  showSelect: boolean; showStatus: boolean; showSampleTag: boolean; selected: boolean;
  onToggle: () => void; onOpen: () => void; onQuick: () => void; onChanged: () => void;
}) {
  const dept = currentDept(d);
  const dec = d.decision;
  const cd = d.deadline ? countdown(d.deadline) : null;
  const cls = [kbd && "kbd", leaving && "leaving", fresh && "fresh", selected && "selected"].filter(Boolean).join(" ");

  return (
    <tr className={cls} data-row={index} onClick={onOpen}>
      {showSelect && (
        <td className="sel-col" onClick={(e) => e.stopPropagation()}>
          {approvable(d) && <input type="checkbox" className="cbx" checked={selected} onChange={onToggle} aria-label={`Seç: ${d.title}`} />}
        </td>
      )}
      <td className="c-doc">
        <div className="cell-doc">
          <FileTile d={d} />
          <div className="cell-main">
            <a href={`/documents/${d.id}`} className="cell-title" title={d.title} onClick={(e) => { e.preventDefault(); onOpen(); }}>{d.title}</a>
            <div className="cell-sub">
              <span className="trunc">{senderOf(d)}</span>
              <span className="sep">·</span>
              <span>{d.intake_number}</span>
              {d.urgency === "Təcili" && <span className="tag-urgent">Təcili</span>}
              {showSampleTag && d.is_sample && <span className="tag-sample">Nümunə</span>}
            </div>
          </div>
        </div>
      </td>
      <td className="c-dept">
        {d.status === "processing" ? (
          <span className="muted" style={{ display: "inline-flex", alignItems: "center", gap: 8 }}><span className="spinner" />{STEP_LABEL[step] ?? "Oxunur"}</span>
        ) : dept ? (
          <span className="tip" tabIndex={dec?.evidence.length ? 0 : undefined}>
            <span className="dept">
              <span className="dept-icon" style={{ background: tint(dept.color), color: ink(dept.color) }}><Icon name={deptIcon(dept.name)} size={15} /></span>
              {dept.name}
            </span>
            {dec && dec.confidence > 0 && <span className="conf" style={{ marginLeft: 34 }}>{confidenceText(dec.confidence, dec.source)}</span>}
            {dec && dec.evidence.length > 0 && (
              <span className="tip-body" role="tooltip">
                <b>Niyə {dec.department?.name ?? dept.name}?</b>
                {dec.evidence.map((e) => <q key={e}>{e}</q>)}
              </span>
            )}
          </span>
        ) : d.status === "pending_review" ? (
          <span className="muted" title={d.error ?? undefined}>Şöbəni seçin</span>
        ) : (
          <span className="muted">—</span>
        )}
      </td>
      <td className="c-due">
        {cd ? (
          <span className={`cd cd-${d.status === "sent" || d.status === "routed" ? "ok" : cd.level}`}>
            <span className="cd-main">{d.status === "sent" || d.status === "routed" ? cd.sub : cd.main}</span>
            {d.status !== "sent" && d.status !== "routed" && <span className="cd-sub">{cd.sub}</span>}
          </span>
        ) : <span className="muted">—</span>}
      </td>
      {showStatus && <td className="c-status"><Status d={d} /></td>}
      <td className="row-actions" onClick={(e) => e.stopPropagation()}>
        {d.status === "processing" && <RunControls id={d.id} title={d.title} compact onCancelled={onChanged} onDiscarded={onChanged} />}
        {approvable(d) && (
          <button className="quick" onClick={onQuick} title={`Təsdiqlə: ${dec!.department!.name} şöbəsinə göndər`} aria-label={`Təsdiqlə: ${dec!.department!.name} şöbəsinə göndər`}>
            <Icon name="check" size={15} width={2.5} />
          </button>
        )}
      </td>
    </tr>
  );
}

function FileTile({ d }: { d: Doc }) {
  const fk = fileKind(d);
  if (fk.kind === "img" && d.has_file) {
    // eslint-disable-next-line @next/next/no-img-element -- local API file, no optimisation needed
    return <span className="ftile ftile-img" aria-hidden="true"><img src={api.fileUrl(d.id)} alt="" loading="lazy" /></span>;
  }
  const icon = fk.kind === "mail" ? "mail" : fk.kind === "img" ? "camera" : "doc";
  return (
    <span className={`ftile ftile-${fk.kind}`} title={fk.label} aria-hidden="true">
      <Icon name={icon} size={15} />
      {(fk.kind === "pdf" || fk.kind === "doc") && <span className="ftile-tag">{fk.label}</span>}
    </span>
  );
}

function Status({ d }: { d: Doc }) {
  const [color, text] =
    d.status === "processing" ? ["var(--primary)", "AI oxuyur"]
      : d.status === "pending_review" ? ["var(--primary)", "Sizi gözləyir"]
      : d.status === "routed" ? ["var(--ink-3)", "Avtomatik göndərildi"]
      : ["var(--success)", "Siz göndərdiniz"];
  return <span className="status"><span className="dot" style={{ background: color }} />{text}</span>;
}

function Kpis({ stats }: { stats: Stats | null }) {
  const v = (x: number | null | undefined) => (x === null || x === undefined ? "—" : <CountUp value={x} format={String} />);
  return (
    <div className="kpis">
      <div className="kpi">
        <span className="kpi-label">Bu gün daxil olub</span>
        <span className="kpi-value">{v(stats?.today)}</span>
        <span className="kpi-sub">dünən {stats?.yesterday ?? "—"}</span>
      </div>
      <div className="kpi kpi-ok">
        <span className="kpi-label">Avtomatik yönləndirilib</span>
        <span className="kpi-value">{v(stats?.auto_routed_today)}</span>
        <span className="kpi-sub">yoxlamasız göndərilib</span>
      </div>
      <div className="kpi kpi-warn">
        <span className="kpi-label">Sizi gözləyir</span>
        <span className="kpi-value">{v(stats?.pending)}</span>
        <span className="kpi-sub">yoxlama növbəsində</span>
      </div>
      <div className="kpi kpi-bad">
        <span className="kpi-label">Gecikən</span>
        <span className="kpi-value">{v(stats?.overdue)}</span>
        <span className="kpi-sub">son müddət keçib</span>
      </div>
    </div>
  );
}

function CountUp({ value, format, ms = 700 }: { value: number; format: (n: number) => string; ms?: number }) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = from.current;
    if (start === value || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      from.current = value;
      const id = requestAnimationFrame(() => setShown(value));
      return () => cancelAnimationFrame(id);
    }
    const t0 = performance.now();
    let id = 0;
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / ms);
      const eased = 1 - Math.pow(1 - k, 3);
      setShown(start + (value - start) * eased);
      if (k < 1) id = requestAnimationFrame(tick);
      else from.current = value;
    };
    id = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(id); from.current = value; };
  }, [value, ms]);
  const n = Number.isInteger(value) ? Math.round(shown) : shown;
  return <>{format(n)}</>;
}

const CONFETTI = ["#2563EB", "#DB2777", "#7C3AED", "#0891B2", "#16A34A", "#EA580C", "#4F46E5"];

function AllDone({ stats, onShowSent }: { stats: Stats | null; onShowSent: () => void }) {
  return (
    <div className="alldone handoff" role="status">
      <div className="alldone-burst" aria-hidden="true">
        {Array.from({ length: 14 }, (_, i) => (
          <span key={i} style={{ ["--a" as string]: `${(360 / 14) * i}deg`, ["--d" as string]: `${70 + (i % 3) * 18}px`, background: CONFETTI[i % CONFETTI.length] }} />
        ))}
      </div>
      <svg className="alldone-check" width="76" height="76" viewBox="0 0 76 76" aria-hidden="true">
        <circle cx="38" cy="38" r="34" />
        <path d="M24 39.5 L34 49 L53 28" />
      </svg>
      <strong>Hamısı hazırdır!</strong>
      <p>
        Gözləyən sənəd qalmadı.
        {stats && stats.today > 0 && <> Bu gün <b>{stats.today}</b> sənəd gəlib, <b>{stats.auto_routed_today}</b>-i AI tərəfindən avtomatik yönləndirilib.</>}
      </p>
      <div className="alldone-actions">
        <button className="btn" onClick={onShowSent}>Göndərilənlərə bax</button>
        <Link href="/upload" className="btn btn-primary"><Icon name="upload" size={16} />Yeni sənəd</Link>
      </div>
    </div>
  );
}
