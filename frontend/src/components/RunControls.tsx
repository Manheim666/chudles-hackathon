"use client";
import { useState } from "react";
import { api, type Doc } from "@/lib/api";
import { Icon } from "./Icon";
import { useShell } from "./Shell";

export function RunControls({ id, title, compact, onCancelled, onDiscarded }: {
  id: number;
  title: string;
  compact?: boolean;
  onCancelled: (d: Doc | undefined) => void;
  onDiscarded: () => void;
}) {
  const { notify } = useShell();
  const [busy, setBusy] = useState<"" | "cancel" | "discard">("");

  const cancel = async () => {
    setBusy("cancel");
    try {
      const d = await api.cancel(id);
      notify({ kind: "info", title: "İşləmə dayandırıldı", text: title });
      onCancelled(d);
    } catch (e) {
      notify({ kind: "warn", title: "Dayandırılmadı", text: (e as Error).message });
    } finally {
      setBusy("");
    }
  };

  const discard = async () => {
    if (!window.confirm(`Sənəd silinsin?\n\n${title}`)) return;
    setBusy("discard");
    try {
      await api.discard(id);
      notify({ kind: "info", title: "Sənəd silindi", text: title });
      onDiscarded();
    } catch (e) {
      notify({ kind: "warn", title: "Silinmədi", text: (e as Error).message });
      setBusy("");
    }
  };

  const cls = compact ? "btn btn-sm" : "btn";
  return (
    <span className="run-controls" onClick={(e) => e.stopPropagation()}>
      <button type="button" className={cls} disabled={!!busy} onClick={cancel} aria-label={`Dayandır: ${title}`} title="Oxunuşu dayandır">
        {busy === "cancel" ? <span className="spinner" /> : <Icon name="stop" size={14} />}
        {compact ? <span className="rc-text">Dayandır</span> : "Dayandır"}
      </button>
      <button type="button" className={`${cls} btn-danger`} disabled={!!busy} onClick={discard} aria-label={`Sil: ${title}`} title="Sənədi sil">
        {busy === "discard" ? <span className="spinner" /> : <Icon name="trash" size={14} />}
        {compact ? <span className="rc-text">Sil</span> : "Sil"}
      </button>
    </span>
  );
}
