import type { Doc } from "./api";

const DEPT_ICON: Record<string, string> = {
  "İnsan resursları şöbəsi": "users",
  KADRLAR: "users",
  "Tədris şöbəsi": "book",
  TEDRIS: "book",
  "Qəbul komissiyası": "cap",
  QEBUL: "cap",
  "Ümumi şöbə": "wrench",
  UMUMI: "wrench",
  "Beynəlxalq əlaqələr şöbəsi": "external",
  BEYNELXALQ: "external",
  "Elm şöbəsi": "flask",
  ELM: "flask",
  "Maliyyə departamenti": "coins",
  MALIYYE: "coins",
  "Maliyyə": "coins",
  "Tələbə işləri": "cap",
  "Elmi işlər": "flask",
  "Mühasibatlıq": "calc",
  "Kadrlar": "users",
  "Təsərrüfat": "wrench",
  "Tədris hissəsi": "book",
};
export const deptIcon = (name: string) => DEPT_ICON[name] ?? "grid";

const SOURCE_LABEL: Record<string, string> = { classifier: "təsnifatçı", llm: "dil modeli" };
export const confidenceText = (confidence: number, source?: string | null) =>
  `Əminlik ${Math.round(confidence * 100)}%${source && SOURCE_LABEL[source] ? ` · ${SOURCE_LABEL[source]}` : ""}`;

const ORIGIN: Record<string, string> = {
  upload: "Kompüterdən", scanner: "Skanerdən", email: "E-poçtdan", eds: "Elektron sənəd sistemindən", phone: "Telefonla", lms: "Tələbə portalından",
};
export const originText = (source: string) => ORIGIN[source] ?? source;

export const tint = (hex: string) => `color-mix(in srgb, ${hex} var(--tile-pct), var(--tile-base))`;
export const ink = (hex: string) => `color-mix(in srgb, ${hex} var(--ink-pct), white)`;

export type Countdown = { level: "ok" | "soon" | "late"; main: string; sub: string };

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

export function fileKind(d: Doc): { kind: "pdf" | "doc" | "img" | "mail" | "txt"; label: string } {
  const ext = (d.original_filename ?? "").split(".").pop()?.toLowerCase() ?? "";
  if (ext === "pdf") return { kind: "pdf", label: "PDF" };
  if (ext === "docx" || ext === "doc") return { kind: "doc", label: "DOC" };
  if (["jpg", "jpeg", "png", "webp"].includes(ext)) return { kind: "img", label: "IMG" };
  if (ext === "eml") return { kind: "mail", label: "EML" };
  return { kind: "txt", label: "TXT" };
}
