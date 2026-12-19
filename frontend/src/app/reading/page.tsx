"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

/** Demo entry point: jumps to whichever document the AI is reading right now. */
export default function ReadingPage() {
  const router = useRouter();
  const [none, setNone] = useState(false);
  useEffect(() => {
    api.documents({ status: "processing", limit: "1" })
      .then((d) => (d[0] ? router.replace(`/documents/${d[0].id}`) : setNone(true)))
      .catch(() => setNone(true));
  }, [router]);
  return (
    <div className="page">
      <h1 className="h1">AI sənədi oxuyur</h1>
      <div className="card placeholder">
        {none ? (
          <>
            <p style={{ margin: "0 0 16px" }}>Hazırda AI heç bir sənədi oxumur. Yeni sənəd əlavə edin — oxunuşu canlı görəcəksiniz.</p>
            <Link href="/upload" className="btn btn-primary">Yeni sənəd</Link>
          </>
        ) : <span className="muted">Yoxlanılır…</span>}
      </div>
    </div>
  );
}
