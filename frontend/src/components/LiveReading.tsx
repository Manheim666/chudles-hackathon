"use client";
import { useEffect, useState } from "react";
import { STEP_LABEL, STEPS, type Department, type Doc } from "@/lib/api";
import { useLive, type LiveData } from "@/lib/live";
import { deptIcon, ink, tint } from "@/lib/ui";
import { Icon } from "./Icon";

const FIELD_LABEL: [string, string][] = [
  ["doc_type", "Növü"], ["sender", "Kimdən"], ["outgoing_number", "Nömrə"], ["doc_date", "Tarix"],
  ["deadline", "Son tarix"], ["urgency", "Təcililik"], ["subject", "Mövzu"],
];

/**
 * Shows the model's work as it happens: the text it read, the fields it extracted, each vote, the dərkənar.
 * Everything shown comes from real `processing_data` events; nothing is simulated.
 */
export function LiveReading({ doc, step: initialStep, departments }: { doc: Doc; step: string; departments: Department[] }) {
  const [step, setStep] = useState(initialStep);
  const [text, setText] = useState(doc.text ?? "");
  const [fields, setFields] = useState<Record<string, string | null> | null>(null);
  const [evidence, setEvidence] = useState<string[]>([]);
  const [suggested, setSuggested] = useState<string | null>(null);
  const [votes, setVotes] = useState<(string | null)[]>([]);
  const [k, setK] = useState(0);
  const [derk, setDerk] = useState<string | null>(null);

  useLive((e) => {
    if (e.type === "processing_step" && e.document_id === doc.id) setStep(e.step);
    if (e.type !== "processing_data" || e.document_id !== doc.id) return;
    const d: LiveData = e.data;
    if (d.text) setText(d.text);
    if (d.fields) setFields(d.fields);
    if (d.evidence) setEvidence(d.evidence);
    if (d.department) setSuggested(d.department);
    if (d.k) setK(d.k);
    if (d.index !== undefined) setVotes((v) => { const n = [...v]; n[d.index!] = d.vote ?? null; return n; });
    if (d.derkenar !== undefined) setDerk(d.derkenar);
  });

  const idx = STEPS.indexOf(step);
  const color = (name: string) => departments.find((x) => x.name === name)?.color ?? "var(--primary)";
  const reading = step === "queued" || step === "ocr" || step === "extract";

  return (
    <div className="live">
      <div className={`live-paper ${text ? "" : "blank"}`} aria-label="Sənədin mətni">
        {reading && <span className="scan" aria-hidden="true" />}
        {text ? <Typewriter key={text.length} text={text} evidence={evidence} /> : (step === "queued" ? "Növbə gözləyir…" : "Mətn oxunur…")}
      </div>

      <div className="live-side">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span className="toast-icon"><Icon name="zap" size={16} /></span>
          <div>
            <div style={{ fontWeight: 700 }}>AI sənədi oxuyur</div>
            <div className="muted" style={{ fontSize: 13 }}>Model bu kompüterdə işləyir</div>
          </div>
        </div>

        <div className="live-steps">
          {STEPS.map((s, i) => (
            <div key={s} className={`ls ${i < idx ? "ok" : i === idx ? "on" : ""}`}>
              <span className="ls-mark">{i < idx ? <Icon name="check" size={12} width={3} /> : i === idx ? <span className="spinner" style={{ width: 10, height: 10 }} /> : null}</span>
              {STEP_LABEL[s]}
            </div>
          ))}
        </div>

        {fields && (
          <dl className="fields" style={{ margin: 0 }}>
            {FIELD_LABEL.filter(([key]) => fields[key]).map(([key, label], i) => (
              <div key={key} className="lf" style={{ animationDelay: `${i * 140}ms` }}>
                <dt>{label}</dt><dd>{fields[key]}</dd>
              </div>
            ))}
          </dl>
        )}

        {k > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <span className="label">Şöbə üçün səsvermə ({votes.filter(Boolean).length}/{k})</span>
            <div className="vote-row">
              {Array.from({ length: k }, (_, i) => {
                const v = votes[i];
                if (v === undefined) return <span key={i} className="vote wait">…</span>;
                if (v === null) return <span key={i} className="vote">cavab yoxdur</span>;
                return <span key={i} className="vote" style={{ background: tint(color(v)), color: ink(color(v)) }}>{v}</span>;
              })}
            </div>
          </div>
        )}

        {suggested && (step === "derkenar" || derk !== null) && (
          <div className="live-result">
            <span className="dept-icon" style={{ background: tint(color(suggested)), color: ink(color(suggested)), width: 34, height: 34 }}><Icon name={deptIcon(suggested)} size={18} /></span>
            <div>
              <div className="muted" style={{ fontSize: 12 }}>AI təklifi</div>
              <div style={{ fontWeight: 700 }}>{suggested}</div>
            </div>
          </div>
        )}
        {derk && <p className="quote" style={{ animation: "handoff 0.3s" }}>{derk}</p>}
      </div>
    </div>
  );
}

/** Reveals the text quickly, like it is being read, then marks the evidence phrases once known. */
function Typewriter({ text, evidence }: { text: string; evidence: string[] }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const step = Math.max(3, Math.ceil(text.length / 90)); // ~1.5 s whatever the length
    const t = setInterval(() => setShown((n) => { if (n >= text.length) { clearInterval(t); return n; } return n + step; }), 16);
    return () => clearInterval(t);
  }, [text]);
  const done = shown >= text.length;
  if (!done) return <>{text.slice(0, shown)}<span className="caret" /></>;
  if (!evidence.length) return <>{text}</>;
  return <>{markAll(text, evidence)}</>;
}

function markAll(text: string, phrases: string[]): React.ReactNode[] {
  const lower = text.toLocaleLowerCase("az");
  const ranges: [number, number][] = [];
  for (const p of phrases) {
    const needle = p.trim().toLocaleLowerCase("az");
    if (needle.length < 2) continue;
    for (let i = lower.indexOf(needle); i >= 0; i = lower.indexOf(needle, i + needle.length)) ranges.push([i, i + needle.length]);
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
