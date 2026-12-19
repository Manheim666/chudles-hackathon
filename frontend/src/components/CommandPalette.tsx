"use client";
import { useEffect, useRef, useState } from "react";
import { api, type ParsedSearch } from "@/lib/api";
import { Icon } from "./Icon";

const EXAMPLES = ["Təcili sənədlər", "Maliyyə şöbəsinə aid məktublar", "Günəş Kitab şirkətindən gələnlər"];

export function CommandPalette({ onClose, onApply }: { onClose: () => void; onApply: (s: ParsedSearch) => void }) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [parsed, setParsed] = useState<ParsedSearch | null>(null);
  const [err, setErr] = useState("");
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    input.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const run = async (text: string) => {
    if (!text.trim()) return;
    setBusy(true);
    setErr("");
    setParsed(null);
    try {
      setParsed(await api.parseSearch(text.trim()));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="palette" role="dialog" aria-label="Sənəd axtarışı">
        <form className="palette-top" onSubmit={(e) => { e.preventDefault(); if (parsed) onApply(parsed); else run(q); }}>
          <Icon name="search" size={18} stroke="#5B6676" />
          <input
            ref={input}
            value={q}
            onChange={(e) => { setQ(e.target.value); setParsed(null); }}
            placeholder="Nə axtarırsınız? Adi sözlərlə yazın"
            aria-label="Axtarış sözü"
          />
          <button type="submit" className="btn btn-primary" disabled={!q.trim() || busy}>Axtar</button>
          <button type="button" className="btn" onClick={onClose}>Bağla</button>
        </form>
        <div className="palette-body">
          {busy && <div className="muted" style={{ display: "flex", gap: 10, alignItems: "center" }}><span className="spinner" />Axtarılır…</div>}
          {err && <div style={{ color: "var(--danger)" }}>Axtarış alınmadı: {err}</div>}
          {parsed && (
            <>
              <div style={{ fontWeight: 600 }}>
                {parsed.ai ? "Belə axtaracağıq:" : "Bu sözlər olan sənədləri göstərəcəyik:"}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {parsed.chips.length ? parsed.chips.map((c) => <span key={c} className="chip">{c}</span>) : <span className="muted">Heç nə tapılmadı</span>}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                <button className="btn btn-primary" onClick={() => onApply(parsed)}>Nəticələri göstər</button>
                <button className="btn" onClick={() => { setParsed(null); input.current?.focus(); }}>Başqa söz yaz</button>
              </div>
            </>
          )}
          {!busy && !parsed && (
            <>
              <div className="muted">Məsələn, bunlardan birinə basın:</div>
              {EXAMPLES.map((ex) => (
                <button key={ex} className="suggest" onClick={() => { setQ(ex); run(ex); }}>{ex}</button>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
