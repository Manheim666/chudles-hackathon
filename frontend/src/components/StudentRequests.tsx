"use client";
import { useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { LogoMark } from "@/components/Logo";
import { api } from "@/lib/api";
import {
  buildLetter, buildText, checkField, checkForm, dateBounds, EMPTY_PERSON, EXTS, initialValues, MAX_MB, ordinal, TEMPLATES,
  type Errors, type Field, type Person, type Template,
} from "@/lib/student";

// Student request flow: pick a template, fill it in, watch the formal letter (ərizə) build up
// beside the form, send. It goes to POST /documents as text; the admin side routes it with AI.
// Used standalone at /send and inside the LMS prototype at /lms, where `profile` comes from
// the logged-in student and the personal fields are not asked again.

export function StudentRequests({ profile }: { profile?: Person }) {
  const [tpl, setTpl] = useState<Template | null>(null);
  const [p, setP] = useState<Person>(profile ?? EMPTY_PERSON);
  const [v, setV] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Errors>({});
  const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState("");
  const [sent, setSent] = useState<{ intake: string; files: number; failed: string[] } | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [over, setOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const addFiles = (list: FileList | null) => {
    if (!list) return;
    const known = new Set(files.map((f) => f.name + f.size));
    setFiles([...files, ...Array.from(list).filter((f) => !known.has(f.name + f.size))]);
    setErrors((cur) => { const next = { ...cur }; delete next.files; return next; });
  };

  const open = (t: Template) => { setTpl(t); setV(initialValues(t, new Date())); setErrors({}); setFail(""); window.scrollTo({ top: 0 }); };
  const back = () => { setTpl(null); setErrors({}); };
  const reset = () => { setTpl(null); setV({}); setErrors({}); setSent(null); setFiles([]); };

  const submit = async (e: React.SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!tpl) return;
    const errs = checkForm(tpl, p, v, files);
    setErrors(errs);
    if (Object.keys(errs).length) {
      document.getElementById(Object.keys(errs)[0])?.focus();
      return;
    }
    setBusy(true);
    setFail("");
    try {
      const fd = new FormData();
      fd.set("text", buildText(tpl, p, v, files.map((f) => f.name), new Date()));
      fd.set("source", "upload");
      const r = await api.upload(fd);
      const failed: string[] = [];
      for (const file of files) {
        const ffd = new FormData();
        ffd.set("file", file);
        ffd.set("source", "upload");
        await api.upload(ffd).catch(() => failed.push(file.name));
      }
      setSent({ intake: r.intake_number, files: files.length - failed.length, failed });
    } catch (err) {
      setFail((err as Error).message || "Server cavab vermir");
    } finally {
      setBusy(false);
    }
  };

  const err = (k: string) => errors[k] && <span className="st-err" id={`${k}-err`}>{errors[k]}</span>;
  const aria = (k: string) => ({ id: k, "aria-invalid": !!errors[k], "aria-describedby": errors[k] ? `${k}-err` : undefined });
  // Editing a field clears its error; the rest stay until the next submit.
  const clear = (k: string) => errors[k] && setErrors((cur) => { const next = { ...cur }; delete next[k]; return next; });
  // Dates and numbers are checked as they are typed; other fields on submit.
  const change = (f: Field, x: string) => {
    setV({ ...v, [f.key]: x });
    const msg = f.type === "date" || f.type === "number" ? (x ? checkField(f, x, new Date()) : "") : "";
    if (msg) setErrors((cur) => ({ ...cur, [f.key]: msg }));
    else clear(f.key);
  };
  const setPerson = (k: keyof Person) => (e: React.ChangeEvent<HTMLInputElement>) => { setP({ ...p, [k]: e.target.value }); clear(k); };

  return (
    <div className={profile ? "st-wrap st-embed" : "st-wrap"}>
      {!profile && (
        <header className="st-top">
          <span className="st-badge"><LogoMark size={36} /></span>
          <div>
            <b>Tələbə müraciətləri</b>
            <span>Bakı Dövlət Universiteti</span>
          </div>
        </header>
      )}

      {sent ? (
        <section className="card st-card st-done" aria-live="polite">
          <span className="done-icon"><Icon name="check" size={20} /></span>
          <h1 className="h1">Müraciətiniz qəbul edildi</h1>
          <p className="lead">Qeydiyyat nömrəsi: <b className="st-num">{sent.intake}</b></p>
          {sent.files > 0 && <p className="muted">{sent.files} əlavə sənəd göndərildi.</p>}
          {sent.failed.length > 0 && <p className="st-err" role="alert">Göndərilmədi: {sent.failed.join(", ")}. Bu faylları kargüzara ayrıca təqdim edin.</p>}
          <p className="muted">Bu nömrəni saxlayın. Müraciət aidiyyəti şöbəyə yönləndiriləcək, cavab yazdığınız əlaqə vasitəsi ilə gələcək.</p>
          <button className="btn btn-primary" onClick={reset}>Yeni müraciət</button>
        </section>
      ) : !tpl ? (
        <section className="st-pick">
          <div>
            <h1 className="h1">Müraciət göndər</h1>
            <p className="lead">Müraciətin növünü seçin. Şablonu doldurun, ərizə hazır olacaq və aidiyyəti şöbəyə gedəcək.</p>
          </div>
          <div className="st-tpls">
            {TEMPLATES.map((t) => (
              <button key={t.id} className="card st-tpl" onClick={() => open(t)}>
                <span className="st-tpl-icon"><Icon name={t.icon} size={20} /></span>
                <b>{t.title}</b>
                <span className="muted">{t.hint}</span>
              </button>
            ))}
          </div>
        </section>
      ) : (
        <form className="st-fill" onSubmit={submit} noValidate>
          <div className="card st-card">
            <div>
              <button type="button" className="btn btn-ghost btn-sm st-back" onClick={back}>
                <span style={{ display: "inline-flex", transform: "rotate(180deg)" }}><Icon name="chevron" size={15} /></span>Şablonlar
              </button>
              <h1 className="h1">{tpl.title}</h1>
              <p className="lead">{tpl.hint}</p>
            </div>

            {profile ? (
              <div className="st-profile">
                <Icon name="lock" size={14} />
                <span>Göndərən: <b>{p.name}</b> · {p.faculty} · {ordinal(p.course)} kurs · {p.studentId}</span>
              </div>
            ) : (
              <fieldset className="st-set">
                <legend className="label">Şəxsi məlumatlar</legend>
                <div className="st-grid">
                  <label className="st-field">Ad, soyad<input className="st-inp" value={p.name} onChange={setPerson("name")} autoComplete="name" {...aria("name")} />{err("name")}</label>
                  <label className="st-field">Tələbə bileti nömrəsi<input className="st-inp" value={p.studentId} onChange={setPerson("studentId")} {...aria("studentId")} />{err("studentId")}</label>
                  <label className="st-field">Fakültə
                    <input className="st-inp" value={p.faculty} onChange={setPerson("faculty")} placeholder="məs.: Fizika" {...aria("faculty")} />{err("faculty")}
                  </label>
                  <label className="st-field">Kurs
                    <input className="st-inp" value={p.course} onChange={setPerson("course")} inputMode="numeric" maxLength={1} placeholder="1-6" {...aria("course")} />{err("course")}
                  </label>
                  <label className="st-field st-wide">E-poçt və ya telefon<input className="st-inp" value={p.contact} onChange={setPerson("contact")} autoComplete="email" {...aria("contact")} />{err("contact")}</label>
                </div>
              </fieldset>
            )}

            <fieldset className="st-set">
              <legend className="label">{tpl.id === "free" ? "Müraciət" : "Ərizənin məzmunu"}</legend>
              <div className="st-grid">
                {tpl.fields.map((f) => (
                  <FieldInput key={f.key} f={f} value={v[f.key] ?? ""} onChange={(x) => change(f, x)} aria={aria(f.key)} error={err(f.key)} />
                ))}
              </div>
            </fieldset>

            <fieldset className="st-set">
              <legend className="label">Əlavə sənədlər <span className="muted">(istəyə görə)</span></legend>
              <div
                className={`drop st-drop ${over ? "over" : ""}`}
                onDragOver={(e) => { e.preventDefault(); setOver(true); }}
                onDragLeave={() => setOver(false)}
                onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
              >
                <span className="drop-icon"><Icon name="upload" size={22} /></span>
                <span className="muted">Faylı bura atın və ya</span>
                <button type="button" className="btn btn-sm" onClick={() => fileInput.current?.click()}>Fayl seçin</button>
                <span className="muted st-drop-note">PDF, Word, şəkil və ya TXT · hər biri ən çox {MAX_MB}&nbsp;MB</span>
                <input ref={fileInput} type="file" accept={EXTS.join(",")} multiple hidden aria-label="Əlavə sənəd seçin" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
              </div>
              {files.length > 0 && (
                <ul className="st-files">
                  {files.map((x, i) => (
                    <li key={x.name + x.size}>
                      <Icon name="doc" size={16} />
                      <span className="trunc" title={x.name}>{x.name}</span>
                      <span className="muted">{Math.max(1, Math.round(x.size / 1024))} KB</span>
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
          </div>

          <aside className="st-preview" aria-label="Ərizənin görünüşü">
            <div className="label">Ərizə belə görünəcək</div>
            <Paper tpl={tpl} p={p} v={v} files={files.map((f) => f.name)} />
          </aside>
        </form>
      )}
    </div>
  );
}

// Limits keep the letter readable: a one-line field stays one line or two, a text block about a page.
const MAX_LINE = 120;
const MAX_TEXT = 2500;

function FieldInput({ f, value, onChange, aria, error }: {
  f: Field; value: string; onChange: (v: string) => void;
  aria: Record<string, unknown>; error: React.ReactNode;
}) {
  const label = <span>{f.label}{f.optional && <span className="muted"> (istəyə görə)</span>}</span>;
  const set = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => onChange(e.target.value);
  const input =
    f.type === "textarea" ? (
      <>
        <textarea className="paste" value={value} onChange={set} placeholder={f.placeholder} maxLength={MAX_TEXT} {...aria} />
        {value.length > MAX_TEXT * 0.8 && <span className="field-note">{value.length} / {MAX_TEXT}</span>}
      </>
    )
    : <input className="st-inp" type={f.type} value={value} onChange={set} placeholder={f.placeholder}
        maxLength={f.type === "text" ? MAX_LINE : undefined} inputMode={f.type === "number" ? "numeric" : undefined}
        min={f.range?.[0]} max={f.range?.[1]} {...(f.type === "date" ? dateBounds(f, new Date()) : {})} {...aria} />;
  return <label className={`st-field ${f.type === "textarea" || f.type === "text" ? "st-wide" : ""}`}>{label}{input}{error}</label>;
}

function Paper({ tpl, p, v, files }: { tpl: Template; p: Person; v: Record<string, string>; files: string[] }) {
  const l = buildLetter(tpl, p, v, files, new Date());
  // "…" marks a blank the student has not filled yet.
  const mark = (s: string) => s.split("…").flatMap((part, i) => (i ? [<span key={i} className="st-blank">______</span>, part] : [part]));
  return (
    <div className="st-paper">
      <div className="st-paper-to">
        <div>{mark(l.to)}</div>
        {l.from.map((x, i) => <div key={i}>{mark(x)}</div>)}
      </div>
      <div className="st-paper-h">{l.heading}</div>
      {l.body.map((x, i) => <p key={i}>{mark(x)}</p>)}
      <div className="st-paper-foot">{l.footer.map((x, i) => <div key={i}>{mark(x)}</div>)}</div>
    </div>
  );
}
