"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, fmtClock, fmtDate, type Department, type Doc } from "@/lib/api";
import { confidenceText, deptIcon, fileKind, ink, originText, tint } from "@/lib/ui";
import { Icon } from "./Icon";
import { useShell } from "./Shell";
import { LiveReading } from "./LiveReading";
import { RunControls } from "./RunControls";
import { DocSkeleton } from "./Skeleton";

export type QueueInfo = { position: number | null; total: number; next: Doc | null; prev: Doc | null; remaining: number };

type Props = {
  docId: number;
  refreshKey: number;
  liveStep?: string;
  departments: Department[];
  queue?: QueueInfo;
  onSent: (d: Doc) => void;
  onChanged: () => void;
  onLater: () => void;
  onBack: () => void;
};

export function DocView({ docId, refreshKey, liveStep, departments, queue, onSent, onChanged, onLater, onBack }: Props) {
  const [doc, setDoc] = useState<Doc | null>(null);
  const [err, setErr] = useState("");
  const { notify } = useShell();

  useEffect(() => {
    api.document(docId).then((d) => { setDoc(d); setErr(""); }).catch((e) => setErr((e as Error).message));
  }, [docId, refreshKey]);

  if (err) return <div className="card empty"><strong>Sənəd açılmadı</strong>{err}</div>;
  if (!doc) return <DocSkeleton />;

  const reopen = async () => {
    try {
      await api.reopen(doc.id);
      setDoc(await api.document(doc.id));
      onChanged();
    } catch (e) {
      notify({ kind: "warn", title: "Geri qaytarılmadı", text: (e as Error).message });
    }
  };

  if (doc.status === "processing") {
    return (
      <div className="docpage handoff">
        <Head doc={doc} actions={<RunControls id={doc.id} title={doc.title} onCancelled={() => onChanged()} onDiscarded={onBack} />} />
        <section className="card live-card" aria-label="AI oxuyur">
          <LiveReading doc={doc} step={liveStep ?? doc.processing_step ?? "queued"} departments={departments} />
        </section>
        <History doc={doc} />
      </div>
    );
  }

  return (
    <div className="docpage handoff">
      <Head doc={doc} />
      <div className="docgrid">
        <div className="paper-col">
          <Letter doc={doc} />
          <History doc={doc} />
        </div>
        <aside className="card decide" aria-label="Qərar">
          {doc.status === "pending_review" ? (
            departments.length ? <Decide key={`${doc.id}:${refreshKey}`} doc={doc} departments={departments} queue={queue} onSent={onSent} onLater={onLater} onBack={onBack} onReprocessed={onChanged} />
              : <div className="muted">Yüklənir…</div>
          ) : <Done doc={doc} onReopen={reopen} />}
        </aside>
      </div>
    </div>
  );
}

function Head({ doc, actions }: { doc: Doc; actions?: React.ReactNode }) {
  return (
    <header className="doc-head">
      <div className="sheet-meta">
        <span className="meta-pill">{doc.intake_number}</span>
        <span className="meta-pill" title="Mənbə">{originText(doc.source)}</span>
        {doc.urgency === "Təcili" && <span className="meta-pill danger">Təcili</span>}
        {doc.is_sample && <span className="tag-sample" title="Sınaq üçün uydurma sənəd; təklif AI tərəfindən verilməyib">Nümunə</span>}
        {doc.sender && doc.sender !== "null" && <span>Kimdən <b>{doc.sender}</b></span>}
        {doc.deadline && <span className={doc.urgency === "Təcili" ? "urgent-text" : undefined}>Son tarix <b>{fmtDate(doc.deadline)}</b></span>}
      </div>
      <h1 className="doc-title">{doc.title}</h1>
      {doc.summary && <p className="doc-summary">{doc.summary}</p>}
      {actions && <div className="doc-head-actions">{actions}</div>}
    </header>
  );
}

function Letter({ doc }: { doc: Doc }) {
  const phrases = doc.decision?.evidence ?? [];
  const kind = fileKind(doc).kind;
  const previewable = doc.has_file && (kind === "img" || kind === "pdf");
  const [view, setView] = useState<"text" | "file">(previewable && !doc.text ? "file" : "text");
  const url = api.fileUrl(doc.id);
  return (
    <section className="letter" aria-label="Məktub">
      <div className="letter-bar">
        {previewable ? (
          <div className="seg seg-sm" role="tablist" aria-label="Görünüş">
            <button role="tab" aria-selected={view === "text"} className={view === "text" ? "on" : ""} onClick={() => setView("text")}>AI-ın oxuduğu mətn</button>
            <button role="tab" aria-selected={view === "file"} className={view === "file" ? "on" : ""} onClick={() => setView("file")}>Orijinal</button>
          </div>
        ) : <span className="label">Məktub</span>}
        {view === "text" && phrases.length > 0 && <span className="legend"><mark>işarələnmiş</mark> sözlərə əsasən AI təklif edib</span>}
        {doc.has_file && <a href={url} target="_blank" rel="noreferrer" className="file-link"><Icon name="external" size={13} />{previewable ? "Yeni pəncərədə aç" : "Orijinal fayl"}</a>}
      </div>
      {view === "file" && previewable ? (
        kind === "pdf" ? (
          <iframe className="original original-pdf" src={url} title={`Orijinal: ${doc.original_filename ?? doc.title}`} />
        ) : (
          <div className="original original-img">
            {/* eslint-disable-next-line @next/next/no-img-element -- local API file, no optimisation needed */}
            <img src={url} alt={`Orijinal: ${doc.original_filename ?? doc.title}`} />
          </div>
        )
      ) : (
        <div className="paper" tabIndex={0} aria-label="Məktubun mətni">
          {doc.text ? (phrases.length ? highlight(doc.text, phrases) : doc.text) : <span className="muted">Mətn hələ oxunmayıb.</span>}
        </div>
      )}
    </section>
  );
}

function Decide({ doc, departments, queue, onSent, onLater, onBack, onReprocessed }: {
  doc: Doc; departments: Department[]; queue?: QueueInfo; onSent: (d: Doc) => void; onLater: () => void; onBack: () => void; onReprocessed: () => void;
}) {
  const hasNext = !!queue?.next;
  const dec = doc.decision;
  const byName = useMemo(() => Object.fromEntries(departments.map((d) => [d.name, d])), [departments]);
  const aiDept = dec?.department ? departments.find((d) => d.id === dec.department!.id) : undefined;
  const [deptId, setDeptId] = useState<number | null>(aiDept?.id ?? null);
  const dept = departments.find((d) => d.id === deptId);
  const [execId, setExecId] = useState<number | null>(aiDept?.executors[0]?.id ?? null);
  const [derk, setDerk] = useState(dec?.derkenar_draft ?? "");
  const [dirty, setDirty] = useState(false);
  const [derkState, setDerkState] = useState<"idle" | "loading" | "unavailable">("idle");
  const [more, setMore] = useState(!dec);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const reqId = useRef(0);

  const regenerate = (dId: number, xId: number | null) => {
    if (dirty) return;
    const id = ++reqId.current;
    setDerkState("loading");
    api.derkenar(doc.id, dId, xId)
      .then((r) => { if (id === reqId.current) { setDerk(r.derkenar_text); setDerkState("idle"); } })
      .catch((e) => {
        if (id !== reqId.current) return;
        setDerkState(e instanceof ApiError && e.status === 503 ? "unavailable" : "idle");
        setDerk("");
      });
  };

  const optionNames = (dec?.scores ?? []).slice(0, 3).map((s) => s.department);
  if (dept && !optionNames.includes(dept.name)) optionNames.push(dept.name);
  const others = departments.filter((d) => d.is_active && !optionNames.includes(d.name));

  const pickDept = (d: Department) => {
    setMore(false);
    if (d.id === deptId) return;
    const x = d.executors[0]?.id ?? null;
    setDeptId(d.id);
    setExecId(x);
    regenerate(d.id, x);
  };
  const pickExec = (xId: number) => {
    if (xId === execId || !deptId) return;
    setExecId(xId);
    regenerate(deptId, xId);
  };

  const send = async () => {
    if (!deptId) return;
    setBusy(true);
    setErr("");
    try {
      onSent(await api.approve(doc.id, { department_id: deptId, executor_id: execId, derkenar_text: derk.trim() }));
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  };

  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  useEffect(() => {
    keys.current = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement).closest("input, textarea, select, [role=dialog]");
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); if (dept && !busy) send(); return; }
      if (typing) return;
      if (e.key === "Escape") onBack();
      const i = ["1", "2", "3"].indexOf(e.key);
      if (i >= 0 && optionNames[i] && byName[optionNames[i]]) pickDept(byName[optionNames[i]]);
    };
  });
  useEffect(() => {
    const h = (e: KeyboardEvent) => keys.current(e);
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  const reprocess = async () => {
    setBusy(true);
    try { await api.reprocess(doc.id); onReprocessed(); } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };

  return (
    <>
      <h2>Hara göndərək?</h2>
      {!dec ? (
        <div className="warn-box">
          {doc.error ? `${doc.error.replace(/\.$/, "")}.` : "AI bu məktubu oxuya bilmədi."} Şöbəni özünüz seçin.
          {!doc.is_sample && <> <button className="link-btn" disabled={busy} onClick={reprocess}>Yenidən cəhd et</button></>}
        </div>
      ) : (
        <p className={`decide-hint ${doc.status === "pending_review" ? "warn" : ""}`}>
          {doc.status === "pending_review" ? "AI tam əmin deyil — yoxlayın." : "AI bu şöbəni təklif edir."}
        </p>
      )}

      {optionNames.length > 0 && (
        <div className="options">
          {optionNames.map((name, idx) => {
            const d = byName[name];
            if (!d) return null;
            const s = dec?.scores.find((x) => x.department === name);
            const on = d.id === deptId;
            return (
              <button key={name} className={`option ${on ? "on" : ""}`} onClick={() => pickDept(d)} aria-pressed={on}>
                <span className="radio" />
                <span className="opt-name">
                  <span className="dept-icon" style={{ background: tint(d.color), color: ink(d.color) }}><Icon name={deptIcon(name)} size={15} /></span>
                  {name}
                </span>
                {s && (
                  <span className="conf" style={{ marginTop: 0 }}>{Math.round(s.share * 100)}%</span>
                )}
                <kbd className="opt-key">{idx + 1}</kbd>
                {s && <span className="opt-bar" style={{ width: `${Math.round(s.share * 100)}%`, background: d.color }} aria-hidden />}
              </button>
            );
          })}
        </div>
      )}
      {more ? (
        <div className="chips" role="group" aria-label="Digər şöbələr">
          {others.map((d) => (
            <button key={d.id} className="chip" onClick={() => pickDept(d)}><span style={{ color: ink(d.color), display: "flex" }}><Icon name={deptIcon(d.name)} size={14} /></span>{d.name}</button>
          ))}
        </div>
      ) : (
        <button className="link-btn more-link" onClick={() => setMore(true)}>+ Başqa şöbə seç</button>
      )}

      {dept && (
        <>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <span className="label">İcraçı</span>
            <div className="chips">
              {dept.executors.map((x) => (
                <button key={x.id} className={`chip ${x.id === execId ? "on" : ""}`} aria-pressed={x.id === execId} onClick={() => pickExec(x.id)} title={x.title}>{x.name}</button>
              ))}
            </div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <label className="label" htmlFor="derk">Dərkənar</label>
            <textarea id="derk" className="derk" value={derk} placeholder="Məsələn: Araşdırıb cavab verin." onChange={(e) => { setDerk(e.target.value); setDirty(true); }} />
            <span className="field-note">
              {derkState === "loading" ? <><span className="spinner" />AI yazır…</>
                : derkState === "unavailable" ? "AI işləmir — mətni özünüz yazın."
                : dirty ? "Sizin mətniniz" : derk ? "AI qaralaması — istəsəniz dəyişin" : ""}
            </span>
          </div>
        </>
      )}

      {err && <div className="warn-box" style={{ color: "var(--danger)" }}>Göndərilmədi: {err}</div>}
      <div className="send-row">
        <button className="btn btn-primary btn-block" disabled={!dept || busy} onClick={send}>
          {busy ? "Göndərilir…" : dept ? <>Göndər: {dept.name}<Icon name="chevron" size={16} width={2.5} /></> : "Şöbə seçin"}
        </button>
        <button className="btn btn-ghost btn-block" onClick={onLater}>{hasNext ? "Keç — sonraya saxla" : "Sonraya saxla"}</button>
        {hasNext && <span className="next-note">Göndərəndən sonra növbəti sənəd açılacaq · <b>{queue!.remaining}</b> gözləyir</span>}
        <span className="hint"><kbd>1</kbd><kbd>2</kbd><kbd>3</kbd> şöbə · <kbd>Ctrl</kbd>+<kbd>Enter</kbd> göndər · <kbd>Esc</kbd> siyahı</span>
      </div>
    </>
  );
}

function Done({ doc, onReopen }: { doc: Doc; onReopen: () => void }) {
  const a = doc.assignment;
  return (
    <>
      <div className="done-head">
        <span className="done-icon"><Icon name="check" size={20} width={2.5} /></span>
        <div>
          <div style={{ fontWeight: 700 }}>Göndərilib: {a?.department.name ?? "—"}</div>
          <div className="muted" style={{ fontSize: 13 }}>
            {a?.decided_by === "ai" ? "AI avtomatik göndərdi" : "Siz göndərdiniz"}
            {a?.executor ? ` · ${a.executor.name}` : ""}
          </div>
        </div>
      </div>
      {a?.derkenar_text && <p className="quote">{a.derkenar_text}</p>}
      <button className="link-btn" style={{ alignSelf: "flex-start" }} onClick={onReopen}>Səhvdir? Geri qaytar</button>
    </>
  );
}

function History({ doc }: { doc: Doc }) {
  if (!doc.events?.length) return null;
  return (
    <details className="card history">
      <summary>Tarixçə <span className="muted">({doc.events.length})</span></summary>
      <ol className="timeline">
        {doc.events.slice().reverse().map((e, i) => (
          <li key={i}>
            <time dateTime={e.time}>{fmtDate(e.time).slice(0, 5)} {fmtClock(e.time)}</time>
            <div><b>{e.actor}</b> — {e.text}</div>
          </li>
        ))}
      </ol>
      {doc.decision && (
        <p className="muted" style={{ margin: "12px 0 0", fontSize: 12 }}>
          Model: {doc.decision.model_name} · {confidenceText(doc.decision.confidence, doc.decision.source)}{doc.decision.latency_ms ? ` · ${(doc.decision.latency_ms / 1000).toFixed(1)} s` : ""}
        </p>
      )}
    </details>
  );
}

function highlight(text: string, phrases: string[]): React.ReactNode[] {
  const ranges: [number, number][] = [];
  const lower = text.toLocaleLowerCase("az");
  for (const p of phrases) {
    const needle = p.trim().toLocaleLowerCase("az");
    if (needle.length < 2) continue;
    let i = lower.indexOf(needle);
    while (i >= 0) {
      ranges.push([i, i + needle.length]);
      i = lower.indexOf(needle, i + needle.length);
    }
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const out: React.ReactNode[] = [];
  let pos = 0;
  for (const [s, e] of ranges) {
    if (s < pos) continue;
    if (s > pos) out.push(text.slice(pos, s));
    out.push(<mark key={s}>{text.slice(s, e)}</mark>);
    pos = e;
  }
  out.push(text.slice(pos));
  return out;
}
