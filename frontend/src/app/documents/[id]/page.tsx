"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useCallback, useEffect, useMemo, useState } from "react";
import { DocView, type QueueInfo } from "@/components/DocView";
import { Icon } from "@/components/Icon";
import { useShell } from "@/components/Shell";
import { api, type Department, type Doc } from "@/lib/api";
import { useLive } from "@/lib/live";

/**
 * One document on its own page: read the letter, choose the department, send.
 * After sending (or "Sonraya saxla") the next document waiting for review opens, so the clerk can work
 * through the queue without going back to the list.
 */
export default function DocumentPage({ params }: { params: Promise<{ id: string }> }) {
  const id = Number(use(params).id);
  const router = useRouter();
  const { notify } = useShell();
  const [departments, setDepartments] = useState<Department[]>([]);
  const [refreshKey, setRefreshKey] = useState(0);
  const [liveStep, setLiveStep] = useState<string | undefined>();
  const [queue, setQueue] = useState<Doc[]>([]);

  useEffect(() => { api.departments().then(setDepartments).catch(() => {}); }, []);

  // Same list and order as the inbox's "Gözləyənlər" tab (newest first).
  const loadQueue = useCallback(() => {
    api.documents({ tab: "review" }).then((d) => setQueue(d.filter((x) => x.status === "pending_review"))).catch(() => {});
  }, []);
  useEffect(() => { loadQueue(); }, [loadQueue]);

  useLive((e) => {
    if (e.type === "processing_data") return; // LiveReading listens to these itself
    if (e.type !== "processing_step") loadQueue();
    const docId = e.type === "processing_step" ? e.document_id : e.document.id;
    if (docId !== id) return;
    if (e.type === "processing_step") { setLiveStep(e.step); return; }
    setRefreshKey((k) => k + 1);
  });

  const info = useMemo<QueueInfo>(() => {
    const idx = queue.findIndex((d) => d.id === id);
    const others = queue.filter((d) => d.id !== id);
    // Next = the first waiting document after this one in list order, wrapping around to the top.
    const after = idx >= 0 ? queue.slice(idx + 1) : [];
    const next = after[0] ?? others[0] ?? null;
    const prev = idx > 0 ? queue[idx - 1] : null;
    return { position: idx >= 0 ? idx + 1 : null, total: queue.length, next, prev, remaining: others.length };
  }, [queue, id]);

  const prevId = info.prev?.id;
  const nextId = info.position && info.position < info.total ? info.next?.id : undefined;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable], [role=dialog]")) return;
      const target = e.key === "ArrowLeft" ? prevId : e.key === "ArrowRight" ? nextId : undefined;
      if (!target) return;
      e.preventDefault();
      router.push(`/documents/${target}`);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [prevId, nextId, router]);

  const goNext = (fallbackToList: boolean) => {
    if (info.next) router.push(`/documents/${info.next.id}`);
    else if (fallbackToList) router.push("/");
  };

  return (
    <div className="page">
      <div className="doc-nav">
        <Link href="/" className="back"><Icon name="arrow-left" size={16} />Gələn sənədlər</Link>
        {info.position && info.total > 1 && (
          <div className="pager" aria-label="Gözləyən sənədlər arasında keçid">
            <span className="muted">{info.position} / {info.total} gözləyir</span>
            <button className="icon-btn" disabled={!info.prev} onClick={() => info.prev && router.push(`/documents/${info.prev.id}`)} aria-label="Əvvəlki sənəd" title="Əvvəlki sənəd">
              <Icon name="chevron" size={16} width={2.25} />
            </button>
            <button className="icon-btn" disabled={!info.next || info.position === info.total} onClick={() => goNext(false)} aria-label="Növbəti sənəd" title="Növbəti sənəd">
              <Icon name="chevron" size={16} width={2.25} />
            </button>
          </div>
        )}
      </div>
      <DocView
        key={id}
        docId={id}
        refreshKey={refreshKey}
        liveStep={liveStep}
        departments={departments}
        queue={info}
        onSent={(d) => {
          notify({
            kind: "ok", title: `${d.assignment?.department.name ?? ""} şöbəsinə göndərildi`,
            text: info.next ? `Növbəti sənəd açıldı · ${info.remaining} qalıb` : "Gözləyən sənəd qalmadı",
            ttl: 7000,
            action: { label: "Geri qaytar", run: () => { api.reopen(d.id).then(loadQueue).catch(() => {}); } },
          });
          goNext(true);
        }}
        onChanged={() => { setRefreshKey((k) => k + 1); loadQueue(); }}
        onLater={() => goNext(true)}
        onBack={() => router.push("/")}
      />
    </div>
  );
}
