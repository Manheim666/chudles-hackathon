"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { RunControls } from "@/components/RunControls";
import { api, currentDept, fmtTime, MAX_UPLOAD_MB, STEPS, TOO_BIG, tooBig, type Doc } from "@/lib/api";
import { useLive } from "@/lib/live";

type Job = { id: number; intake: string; name: string; step: string; doc?: Doc };

const SOURCES: [string, string][] = [["upload", "Kompüterdən"], ["scanner", "Skanerdən"], ["email", "E-poçtdan"], ["eds", "Elektron sənəd sistemindən"], ["phone", "Telefonla"]];
const ACCEPT = ".pdf,.jpg,.jpeg,.png,.webp,.docx,.txt,.eml";
const CANCELLED = "İşləmə dayandırıldı";

export default function UploadPage() {
  const [over, setOver] = useState(false);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [source, setSource] = useState("upload");
  const [paste, setPaste] = useState("");
  const [err, setErr] = useState("");
  const [recent, setRecent] = useState<Doc[]>([]);
  const fileInput = useRef<HTMLInputElement>(null);
  const camInput = useRef<HTMLInputElement>(null);

  const loadRecent = () => api.documents({ limit: "6" }).then((d) => setRecent(d.filter((x) => !x.is_sample))).catch(() => {});
  useEffect(() => { loadRecent(); }, []);

  useLive((e) => {
    if (e.type === "processing_data") return;
    if (e.type === "processing_step")
      setJobs((js) => js.map((j) => (j.id === e.document_id ? { ...j, step: e.step } : j)));
    if (e.type === "document_routed")
      setJobs((js) => js.map((j) => (j.id === e.document.id ? { ...j, step: "done", doc: e.document } : j)));
    if (e.type !== "processing_step") loadRecent();
  });

  const unfinished = jobs.filter((j) => j.step !== "done" && j.step !== "cancelled").map((j) => j.id).join(",");
  useEffect(() => {
    if (!unfinished) return;
    const ids = unfinished.split(",").map(Number);
    const timer = setInterval(async () => {
      const docs = await Promise.all(ids.map((id) => api.document(id).catch(() => null)));
      setJobs((js) => js.map((j) => {
        const d = docs.find((x) => x?.id === j.id);
        if (!d || j.step === "cancelled") return j;
        if (d.status !== "processing") return { ...j, step: "done", doc: d };
        return d.processing_step && d.processing_step !== j.step ? { ...j, step: d.processing_step } : j;
      }));
    }, 2000);
    return () => clearInterval(timer);
  }, [unfinished]);

  const send = async (fd: FormData, name: string) => {
    fd.set("source", source);
    try {
      const r = await api.upload(fd);
      setJobs((js) => [{ id: r.id, intake: r.intake_number, name, step: "queued" }, ...js]);
    } catch (e) {
      setErr(`${name} — ${(e as Error).message}`);
    }
  };

  const sendFiles = (files: FileList | null) => {
    if (!files) return;
    const all = Array.from(files);
    const big = all.filter(tooBig);
    setErr(big.length ? `${big.map((f) => f.name).join(", ")} — ${TOO_BIG}` : "");
    for (const f of all.filter((x) => !tooBig(x))) {
      const fd = new FormData();
      fd.set("file", f);
      send(fd, f.name);
    }
  };

  const dropRef = useRef(sendFiles);
  useEffect(() => { dropRef.current = sendFiles; });
  useEffect(() => {
    const hasFiles = (e: DragEvent) => !!e.dataTransfer?.types.includes("Files");
    let depth = 0;
    const enter = (e: DragEvent) => { if (hasFiles(e)) { depth++; setOver(true); } };
    const leave = (e: DragEvent) => { if (hasFiles(e) && --depth <= 0) { depth = 0; setOver(false); } };
    const over = (e: DragEvent) => { if (hasFiles(e)) e.preventDefault(); };
    const drop = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      setOver(false);
      dropRef.current(e.dataTransfer?.files ?? null);
    };
    window.addEventListener("dragenter", enter);
    window.addEventListener("dragleave", leave);
    window.addEventListener("dragover", over);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("dragover", over);
      window.removeEventListener("drop", drop);
    };
  }, []);

  const sendText = () => {
    if (!paste.trim()) return;
    setErr("");
    const fd = new FormData();
    fd.set("text", paste);
    send(fd, paste.trim().split("\n")[0].slice(0, 60));
    setPaste("");
  };

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1 className="h1">Yeni sənəd</h1>
          <p className="lead">Məktubu əlavə edin — AI onu oxuyub hansı şöbəyə getməli olduğunu təklif edəcək.</p>
        </div>
      </header>

      <div className="upload-grid">
      <div className="upload-main">
      <div
        className={`drop ${over ? "over" : ""}`}
      >
        <span className="drop-icon"><Icon name="upload" size={26} /></span>
        <div className="drop-title">Faylı səhifənin istənilən yerinə atın</div>
        <div className="muted">PDF, Word, şəkil və ya e-poçt faylı · ən çox {MAX_UPLOAD_MB}&nbsp;MB</div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center", marginTop: 6 }}>
          <button className="btn btn-primary" onClick={() => fileInput.current?.click()}>Fayl seç</button>
          <button className="btn" onClick={() => camInput.current?.click()}><Icon name="camera" size={16} />Şəkil çək</button>
        </div>
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginTop: 6, whiteSpace: "nowrap" }} className="muted">
          Haradan gəlib?
          <select className="select" value={source} onChange={(e) => setSource(e.target.value)}>
            {SOURCES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <input ref={fileInput} type="file" accept={ACCEPT} multiple hidden onChange={(e) => { sendFiles(e.target.files); e.target.value = ""; }} />
        <input ref={camInput} type="file" accept="image/*" capture="environment" hidden onChange={(e) => { sendFiles(e.target.files); e.target.value = ""; }} />
      </div>

      {jobs.length > 0 && (
        <section aria-label="Yüklənən fayllar" aria-live="polite">
          <div className="card jobs">
            {jobs.map((j) => (
              <JobRow key={j.id} job={j}
                onCancelled={(d) => setJobs((js) => js.map((x) => (x.id === j.id ? { ...x, step: "cancelled", doc: d ?? x.doc } : x)))}
                onDiscarded={() => { setJobs((js) => js.filter((x) => x.id !== j.id)); loadRecent(); }} />
            ))}
          </div>
        </section>
      )}

      {err && <div className="warn-box" role="alert" style={{ color: "var(--danger)" }}>Əlavə olunmadı: {err}</div>}

      <section className="card paste-card">
        <div className="label">Fayl yoxdur? Mətni yapışdırın</div>
        <textarea aria-label="Məktubun mətni" className="paste" value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="Hörmətli rektor, …" />
        <button className="btn btn-primary" style={{ alignSelf: "flex-start" }} disabled={!paste.trim()} onClick={sendText}>Əlavə et</button>
      </section>
      </div>

      <aside className="upload-side">
        <section className="card side-section">
          <div className="label">Son əlavə olunanlar</div>
          {recent.length > 0 ? (
            <ul className="recent">
              {recent.map((d) => (
                <li key={d.id}>
                  <Link href={`/documents/${d.id}`}>
                    <span className="trunc">{d.title}</span>
                    <span className="muted" style={{ flex: "none" }}>{fmtTime(d.received_at)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : <p className="muted" style={{ margin: 0, fontSize: 13 }}>Hələ heç nə əlavə olunmayıb.</p>}
        </section>
        <p className="lock-note"><Icon name="lock" size={14} />Fayllar bu kompüterdən kənara çıxmır.</p>
      </aside>
      </div>
    </div>
  );
}

const JOB_STEP: Record<string, [string, string]> = {
  queued: ["Növbədə", "var(--ink-3)"],
  ocr: ["Mətn tanınır (OCR)", "#0e7490"],
  extract: ["Məlumat çıxarılır", "#7c3aed"],
  classify: ["Təsnif olunur", "var(--primary)"],
  derkenar: ["Dərkənar yazılır", "#4f46e5"],
  done: ["Hazırdır", "var(--success)"],
  failed: ["Oxunmadı", "var(--warning)"],
  cancelled: ["Dayandırıldı", "var(--ink-3)"],
};

function JobRow({ job, onCancelled, onDiscarded }: { job: Job; onCancelled: (d: Doc | undefined) => void; onDiscarded: () => void }) {
  const d = job.doc;
  const cancelled = job.step === "cancelled" || d?.error === CANCELLED;
  const failed = !cancelled && job.step === "done" && !d?.decision;
  const step = cancelled ? "cancelled" : failed ? "failed" : job.step;
  const finished = step === "done" || failed || cancelled;
  const idx = finished ? STEPS.length : Math.max(STEPS.indexOf(step), 0);
  const pct = Math.max(Math.round(((idx + (finished ? 0 : 0.5)) / STEPS.length) * 100), 5);
  const [label, color] = JOB_STEP[step] ?? JOB_STEP.queued;
  const dept = d ? currentDept(d) : null;
  const side = failed || cancelled ? "şöbəni özünüz seçin"
    : step === "done" && dept && d?.decision ? `${dept.name} · ${Math.round(d.decision.confidence * 100)}%`
    : "gözləyin…";
  return (
    <div className={`job ${finished ? "" : "running"}`} style={{ ["--c" as string]: color }}>
      <span className="job-icon"><Icon name="doc" size={18} /></span>
      <Link href={`/documents/${job.id}`} className="job-main">
        <strong title={job.name}>{job.name}</strong>
        <span className="bar" role="progressbar" aria-label={label} aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><div style={{ width: `${pct}%` }} /></span>
      </Link>
      <span className="job-badge">{label}</span>
      {finished ? <span className="job-side" title={side}>{side}</span>
        : <RunControls id={job.id} title={job.name} compact onCancelled={onCancelled} onDiscarded={onDiscarded} />}
    </div>
  );
}
