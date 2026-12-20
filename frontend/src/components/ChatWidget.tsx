"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { askChatbot, chatEnabled, type ChatSource } from "@/lib/api";

type Msg = { from: "bot" | "user"; text: string; sources?: ChatSource[]; muted?: boolean; failed?: string };

const GREETING: Msg = { from: "bot", text: "Salam! Universitetin rəsmi sənədləri əsasında suallarınıza cavab verirəm." };
const SLOW_AFTER_MS = 8000;
const COLD_AFTER_MS = 30_000;

const chatIcon = (
  <svg width={26} height={26} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 5h16v11H9l-5 4z" /><path d="M8 9.5h8M8 12.5h5" />
  </svg>
);

export function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([GREETING]);
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const [slow, setSlow] = useState(false);
  const [cold, setCold] = useState(false);
  const [shown, setShown] = useState<string | null>(null);
  const pending = useRef<AbortController | null>(null);
  const [enabled, setEnabled] = useState(false);
  useEffect(() => { void chatEnabled().then(setEnabled); }, []);

  useEffect(() => { if (open) inputRef.current?.focus(); }, [open]);
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight }); }, [msgs, busy, slow]);
  useEffect(() => () => pending.current?.abort(), []);

  async function ask(question: string) {
    const ctl = new AbortController();
    pending.current = ctl;
    setBusy(true);
    setSlow(false);
    setCold(false);
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    const coldTimer = setTimeout(() => setCold(true), COLD_AFTER_MS);
    try {
      const r = await askChatbot(question, ctl.signal);
      setMsgs((m) => [...m, r.found ? { from: "bot", text: r.answer, sources: r.sources } : { from: "bot", text: r.answer, muted: true }]);
    } catch (err) {
      if (ctl.signal.aborted) return;
      setMsgs((m) => [...m, { from: "bot", text: (err as Error).message, failed: question }]);
    } finally {
      clearTimeout(timer);
      clearTimeout(coldTimer);
      if (!ctl.signal.aborted) { setBusy(false); setSlow(false); setCold(false); }
    }
  }

  function send(e: React.FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    setMsgs((m) => [...m, { from: "user", text }]);
    setDraft("");
    ask(text);
  }

  function retry(i: number, question: string) {
    setMsgs((m) => m.filter((_, j) => j !== i));
    ask(question);
  }

  if (!enabled) return null;
  return (
    <div className="chat-widget" onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}>
      {open && (
        <section className="chat-panel" role="dialog" aria-label="Çatbot">
          <header className="chat-head">
            <b>Köməkçi</b>
            <button type="button" className="chat-close" onClick={() => setOpen(false)} aria-label="Bağla"><Icon name="x" size={18} /></button>
          </header>
          <div className="chat-list" ref={listRef} aria-live="polite">
            {msgs.map((m, i) => (
              <div key={i} className={`chat-msg ${m.from}${m.muted ? " muted" : ""}`}>
                {m.text}
                {m.failed && !busy && <button type="button" className="chat-chip" onClick={() => retry(i, m.failed!)}>Yenidən cəhd et</button>}
                {m.sources && m.sources.length > 0 && (
                  <div className="chat-sources">
                    {m.sources.map((s) => {
                      const id = `${i}-${s.n}`;
                      return (
                        <div key={s.n}>
                          <button type="button" className="chat-chip" aria-expanded={shown === id} onClick={() => setShown(shown === id ? null : id)}>
                            [{s.n}] {s.title}{s.section ? ` · ${s.section}` : ""}
                          </button>
                          {shown === id && <p className="chat-excerpt">{s.excerpt}{s.url && <a href={s.url} target="_blank" rel="noreferrer">Mənbəyə keç</a>}</p>}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
            {busy && (
              <p className="chat-msg bot muted chat-wait" role="status">
                <span className="spinner" aria-hidden="true" />
                <span>
                  {slow ? "Cavab hazırlanır, bir neçə saniyə..." : "Yazır..."}
                  {cold && <><br />Model yüklənir, ilk cavab gec gələ bilər.</>}
                </span>
              </p>
            )}
          </div>
          <form className="chat-form" onSubmit={send}>
            <input ref={inputRef} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={busy ? "Cavab gözlənilir…" : "Mesajınızı yazın"} aria-label="Mesaj" readOnly={busy} aria-busy={busy} />
            <button type="submit" className="chat-send" disabled={busy || !draft.trim()}>Göndər</button>
          </form>
        </section>
      )}
      <button type="button" className="chat-fab" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={open ? "Çatbotu bağla" : "Çatbotu aç"}>
        {open ? <Icon name="x" size={24} /> : chatIcon}
      </button>
    </div>
  );
}
