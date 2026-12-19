import type { Doc } from "./api";

/** Icon per department (names come from the database; unknown departments get a generic dot). */
const DEPT_ICON: Record<string, string> = {
  "Maliyyə": "coins",
  "Tələbə işləri": "cap",
  "Elmi işlər": "flask",
  "Mühasibatlıq": "calc",
  "Kadrlar": "users",
  "Təsərrüfat": "wrench",
  "Tədris hissəsi": "book",
};
export const deptIcon = (name: string) => DEPT_ICON[name] ?? "grid";

/** Pastel tile behind a department icon; strength and base come from the theme (globals.css). */
export const tint = (hex: string) => `color-mix(in srgb, ${hex} var(--tile-pct), var(--tile-base))`;
/** The department colour for icons and marks: the dark tone as-is in light mode, lifted toward white in dark mode. */
export const ink = (hex: string) => `color-mix(in srgb, ${hex} var(--ink-pct), white)`;

export type Countdown = { level: "ok" | "soon" | "late"; main: string; sub: string };

/** "2 gün qalıb" / "Sabah" / "3 gün gecikib" from a YYYY-MM-DD deadline. Client-side only (uses today's date). */
export function countdown(deadline: string, today = new Date()): Countdown {
  const [y, m, d] = deadline.split("-").map(Number);
  const due = new Date(y, m - 1, d);
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const days = Math.round((due.getTime() - start.getTime()) / 86400000);
  const sub = `${String(d).padStart(2, "0")}.${String(m).padStart(2, "0")}.${y}`;
  if (days < 0) return { level: "late", main: `${-days} gün gecikib`, sub };
  if (days === 0) return { level: "late", main: "Bu gün", sub };
  if (days === 1) return { level: "soon", main: "Sabah", sub };
  if (days <= 3) return { level: "soon", main: `${days} gün qalıb`, sub };
  return { level: "ok", main: `${days} gün qalıb`, sub };
}

/** File-type tile for the list thumbnail; images show the real picture. */
export function fileKind(d: Doc): { kind: "pdf" | "doc" | "img" | "mail" | "txt"; label: string } {
  const ext = (d.original_filename ?? "").split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return { kind: "pdf", label: "PDF" };
  if (ext === "docx" || ext === "doc") return { kind: "doc", label: "DOC" };
  if (["jpg", "jpeg", "png", "webp"].includes(ext)) return { kind: "img", label: "IMG" };
  if (ext === "eml") return { kind: "mail", label: "EML" };
  return { kind: "txt", label: "TXT" };
}
