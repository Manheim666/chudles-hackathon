// Student request form: validation and the text sent to POST /documents.

// Same list the backend accepts (backend/app/routers/documents.py ALLOWED).
export const EXTS = [".pdf", ".jpg", ".jpeg", ".png", ".webp", ".docx", ".txt"];
export const MAX_MB = 10;
// Azerbaijani ordinal suffix: 1-ci, 3-cü, 6-cı.
export const COURSE: Record<number, string> = { 1: "ci", 2: "ci", 3: "cü", 4: "cü", 5: "ci", 6: "cı" };

export type Form = { name: string; studentId: string; faculty: string; course: string; contact: string; type: string; subject: string; message: string };
export const EMPTY: Form = { name: "", studentId: "", faculty: "", course: "", contact: "", type: "", subject: "", message: "" };

export function checkForm(f: Form, files: File[]): Partial<Record<keyof Form | "files", string>> {
  const e: Partial<Record<keyof Form | "files", string>> = {};
  if (f.name.trim().split(/\s+/).length < 2) e.name = "Ad və soyadınızı yazın";
  if (!/^[A-Za-z0-9-]{4,20}$/.test(f.studentId.trim())) e.studentId = "Tələbə bileti nömrəsini yoxlayın";
  if (!f.faculty) e.faculty = "Fakültəni seçin";
  if (!f.course) e.course = "Kursu seçin";
  if (!/^\S+@\S+\.\S+$/.test(f.contact.trim()) && !/^\+?[\d\s()-]{9,}$/.test(f.contact.trim())) e.contact = "E-poçt və ya telefon nömrəsi yazın";
  if (!f.type) e.type = "Müraciətin növünü seçin";
  if (f.message.trim().length < 15) e.message = "Müraciəti bir neçə cümlə ilə yazın";
  const bad = files.find((x) => !EXTS.some((ext) => x.name.toLowerCase().endsWith(ext)) || x.size > MAX_MB * 1024 * 1024);
  if (bad) e.files = `${bad.name}: yalnız PDF, Word, şəkil və ya TXT, ${MAX_MB} MB-dan kiçik`;
  return e;
}

export function buildText(f: Form, files: File[]): string {
  return [
    `Tələbə müraciəti: ${f.type}${f.subject.trim() ? ` — ${f.subject.trim()}` : ""}`,
    `Ad, soyad: ${f.name.trim()}`,
    `Tələbə bileti: ${f.studentId.trim()}`,
    `Fakültə: ${f.faculty}, ${f.course}-${COURSE[Number(f.course)]} kurs`,
    `Əlaqə: ${f.contact.trim()}`,
    files.length ? `Əlavə fayllar: ${files.map((x) => x.name).join(", ")}` : "",
    "",
    f.message.trim(),
  ].filter((l, i) => l !== "" || i === 6).join("\n");
}

