"use client";
import { useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { LogoMark } from "@/components/Logo";
import { api } from "@/lib/api";
import { buildText, checkForm, COURSE, EMPTY, EXTS, MAX_MB, type Form } from "@/lib/student";

// Student-facing request form. Each request goes to POST /documents as text; the admin side
// routes it with AI like any other incoming letter.

const TYPES = ["Arayış", "Transkript", "Yataqxana", "Akademik məzuniyyət", "Təqaüd", "İmtahan və qiymət", "Təhsil haqqı", "Digər"];
const FACULTIES = [
  "Mexanika-riyaziyyat", "Tətbiqi riyaziyyat və kibernetika", "Fizika", "Kimya", "Biologiya",
  "Ekologiya və torpaqşünaslıq", "Coğrafiya", "Geologiya", "Filologiya", "Jurnalistika", "Tarix",
  "Beynəlxalq münasibətlər və iqtisadiyyat", "Hüquq", "Sosial elmlər və psixologiya", "Şərqşünaslıq",
  "Kitabxanaçılıq-informasiya", "İlahiyyat", "Digər",
];
export default function SendPage() {
  const [f, setF] = useState<Form>(EMPTY);
  const [files, setFiles] = useState<File[]>([]);
  const [errors, setErrors] = useState<ReturnType<typeof checkForm>>({});
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState("");
  const [sent, setSent] = useState<{ intake: string; files: number; fileErr: string[] } | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  const addFiles = (list: FileList | null) => {
    // Copy now: the input is cleared right after, which empties the live FileList.
    const picked = Array.from(list ?? []);
    setFiles((cur) => [...cur, ...picked].slice(0, 5));
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs = checkForm(f, files);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    setFail("");
    try {
      const fd = new FormData();
      fd.set("text", buildText(f, files));
      fd.set("source", "upload");
      const r = await api.upload(fd);
      // shortcut: backend takes one file OR text per document, so attachments go as separate documents; link them once the API has a parent id.
      const fileErr: string[] = [];
      for (const file of files) {
        const ffd = new FormData();
        ffd.set("file", file);
        ffd.set("source", "upload");
        await api.upload(ffd).catch(() => fileErr.push(file.name));
      }
      setSent({ intake: r.intake_number, files: files.length - fileErr.length, fileErr });
    } catch (err) {
      setFail((err as Error).message || "Server cavab vermir");
    } finally {
      setBusy(false);
    }
  };

  const reset = () => { setF(EMPTY); setFiles([]); setErrors({}); setSent(null); };
  const err = (k: keyof typeof errors) => errors[k] && <span className="st-err" id={`${k}-err`}>{errors[k]}</span>;
  const aria = (k: keyof typeof errors) => ({ "aria-invalid": !!errors[k], "aria-describedby": errors[k] ? `${k}-err` : undefined });

  return (
    <div className="st-wrap">
      <header className="st-top">
        <span className="st-badge"><LogoMark size={36} /></span>
        <div>
          <b>Tələbə müraciətləri</b>
          <span>Bakı Dövlət Universiteti</span>
        </div>
      </header>

      {sent ? (
        <section className="card st-card st-done" aria-live="polite">
          <span className="done-icon"><Icon name="check" size={20} /></span>
          <h1 className="h1">Müraciətiniz qəbul edildi</h1>
          <p className="lead">Qeydiyyat nömrəsi: <b className="st-num">{sent.intake}</b></p>
          <p className="muted">Bu nömrəni saxlayın. Müraciət aidiyyəti şöbəyə yönləndiriləcək, cavab yazdığınız əlaqə vasitəsi ilə gələcək.</p>
          {sent.files > 0 && <p className="muted">{sent.files} fayl əlavə olundu.</p>}
          {sent.fileErr.length > 0 && <div className="warn-box">Bu fayllar göndərilmədi: {sent.fileErr.join(", ")}</div>}
          <button className="btn btn-primary" onClick={reset}>Yeni müraciət</button>
        </section>
      ) : (
        <form className="card st-card" onSubmit={submit} noValidate>
          <div>
            <h1 className="h1">Müraciət göndər</h1>
            <p className="lead">Formu doldurun, lazım olsa sənəd əlavə edin. Müraciət birbaşa aidiyyəti şöbəyə çatacaq.</p>
          </div>

          <fieldset className="st-set">
            <legend className="label">Şəxsi məlumatlar</legend>
            <div className="st-grid">
              <label className="st-field">Ad, soyad<input className="st-inp" value={f.name} onChange={set("name")} autoComplete="name" {...aria("name")} />{err("name")}</label>
              <label className="st-field">Tələbə bileti nömrəsi<input className="st-inp" value={f.studentId} onChange={set("studentId")} {...aria("studentId")} />{err("studentId")}</label>
              <label className="st-field">Fakültə
                <select className="st-inp" value={f.faculty} onChange={set("faculty")} {...aria("faculty")}>
                  <option value="">Seçin</option>
                  {FACULTIES.map((x) => <option key={x}>{x}</option>)}
                </select>{err("faculty")}
              </label>
              <label className="st-field">Kurs
                <select className="st-inp" value={f.course} onChange={set("course")} {...aria("course")}>
                  <option value="">Seçin</option>
                  {[1, 2, 3, 4, 5, 6].map((x) => <option key={x} value={x}>{x}-{COURSE[x]} kurs</option>)}
                </select>{err("course")}
              </label>
              <label className="st-field st-wide">E-poçt və ya telefon<input className="st-inp" value={f.contact} onChange={set("contact")} autoComplete="email" {...aria("contact")} />{err("contact")}</label>
            </div>
          </fieldset>

          <fieldset className="st-set">
            <legend className="label">Müraciətin növü</legend>
            <div className="chips" role="radiogroup" aria-describedby={errors.type ? "type-err" : undefined}>
              {TYPES.map((t) => (
                <button type="button" key={t} role="radio" aria-checked={f.type === t} className={`chip ${f.type === t ? "on" : ""}`} onClick={() => setF({ ...f, type: t })}>{t}</button>
              ))}
            </div>
            {err("type")}
          </fieldset>

          <fieldset className="st-set">
            <legend className="label">Müraciət</legend>
            <label className="st-field"><span>Mövzu <span className="muted">(istəyə görə)</span></span><input className="st-inp" value={f.subject} onChange={set("subject")} maxLength={120} /></label>
            <label className="st-field">Mətn<textarea className="paste" value={f.message} onChange={set("message")} placeholder="Hörmətli dekan, …" {...aria("message")} />{err("message")}</label>
          </fieldset>

          <fieldset className="st-set">
            <legend className="label">Sənədlər <span className="muted">(istəyə görə, 5-ə qədər)</span></legend>
            <div
              className={`drop st-drop ${over ? "over" : ""}`}
              onDragOver={(e) => { e.preventDefault(); setOver(true); }}
              onDragLeave={() => setOver(false)}
              onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
            >
              <span className="drop-icon"><Icon name="upload" size={22} /></span>
              <div className="muted">Faylı bura atın və ya</div>
              <button type="button" className="btn" onClick={() => fileInput.current?.click()}>Fayl seç</button>
              <div className="muted" style={{ fontSize: 12 }}>PDF, Word, şəkil · {MAX_MB} MB-a qədər</div>
              <input ref={fileInput} type="file" accept={EXTS.join(",")} multiple hidden onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
            </div>
            {files.length > 0 && (
              <ul className="st-files">
                {files.map((x, i) => (
                  <li key={i}>
                    <Icon name="doc" size={16} /><span className="trunc">{x.name}</span>
                    <span className="muted">{x.size < 1024 * 1024 ? `${Math.ceil(x.size / 1024)} KB` : `${(x.size / 1024 / 1024).toFixed(1)} MB`}</span>
                    <button type="button" className="icon-btn" aria-label={`${x.name} sil`} onClick={() => setFiles(files.filter((_, j) => j !== i))}><Icon name="x" size={14} /></button>
                  </li>
                ))}
              </ul>
            )}
            {err("files")}
          </fieldset>

          {fail && <div className="warn-box" style={{ color: "var(--danger)" }}>Göndərilmədi: {fail}</div>}
          <button type="submit" className="btn btn-primary btn-block" disabled={busy}>{busy ? "Göndərilir…" : "Göndər"}</button>
          <p className="lock-note"><Icon name="lock" size={14} />Məlumatlarınız yalnız universitet daxilində işlənir.</p>
        </form>
      )}
    </div>
  );
}
