"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";

type Msg = { from: "bot" | "user"; text: string };

const GREETING: Msg = { from: "bot", text: "Salam! Ərizə ilə bağlı sualınızı yazın." };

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

  useEffect(() => { if (open) inputRef.current?.focus(); }, [open]);
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight }); }, [msgs]);

  function send(e: React.FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text) return;
    setMsgs((m) => [...m, { from: "user", text }]);
    setDraft("");
  }

  return (
    <div className="chat-widget" onKeyDown={(e) => { if (e.key === "Escape") setOpen(false); }}>
      {open && (
        <section className="chat-panel" role="dialog" aria-label="Çatbot">
          <header className="chat-head">
            <b>Köməkçi</b>
            <button type="button" className="chat-close" onClick={() => setOpen(false)} aria-label="Bağla"><Icon name="x" size={18} /></button>
          </header>
          <div className="chat-list" ref={listRef} aria-live="polite">
            {msgs.map((m, i) => <p key={i} className={`chat-msg ${m.from}`}>{m.text}</p>)}
          </div>
          <form className="chat-form" onSubmit={send}>
            <input ref={inputRef} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Mesajınızı yazın" aria-label="Mesaj" />
            <button type="submit" className="chat-send" disabled={!draft.trim()}>Göndər</button>
          </form>
        </section>
      )}
      <button type="button" className="chat-fab" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={open ? "Çatbotu bağla" : "Çatbotu aç"}>
        {open ? <Icon name="x" size={24} /> : chatIcon}
      </button>
    </div>
  );
}
