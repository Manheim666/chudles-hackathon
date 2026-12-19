type Filterable = { title: string; sender: string | null; intake_number: string; deadline: string | null };

export type DeadlinePreset = "" | "today" | "3days" | "week" | "overdue" | "custom";
export type DocFilter = { q: string; preset: DeadlinePreset; from: string; to: string };

export const EMPTY_FILTER: DocFilter = { q: "", preset: "", from: "", to: "" };

export const DEADLINE_PRESETS: [DeadlinePreset, string][] = [
  ["", "İstənilən tarix"],
  ["today", "Bu gün"],
  ["3days", "3 gün ərzində"],
  ["week", "Bu həftə"],
  ["overdue", "Vaxtı keçmiş"],
  ["custom", "Tarix aralığı"],
];

const pad = (n: number) => String(n).padStart(2, "0");
export const isoDay = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

export function deadlineRange(f: DocFilter, today: Date): [string, string] | null {
  const t = isoDay(today);
  switch (f.preset) {
    case "today": return [t, t];
    case "3days": return [t, isoDay(addDays(today, 3))];
    case "week": return [t, isoDay(addDays(today, (7 - today.getDay()) % 7))];
    case "overdue": return ["", isoDay(addDays(today, -1))];
    case "custom": return f.from || f.to ? [f.from, f.to] : null;
    default: return null;
  }
}

export const isFiltering = (f: DocFilter) => !!f.q.trim() || deadlineRange(f, new Date()) !== null;

export function filterDocs<T extends Filterable>(docs: T[], f: DocFilter, today = new Date()): T[] {
  const words = f.q.trim().toLocaleLowerCase("az").split(/\s+/).filter(Boolean);
  const range = deadlineRange(f, today);
  if (!words.length && !range) return docs;
  return docs.filter((d) => {
    if (words.length) {
      const hay = `${d.title} ${d.sender ?? ""} ${d.intake_number}`.toLocaleLowerCase("az");
      if (!words.every((w) => hay.includes(w))) return false;
    }
    if (range) {
      if (!d.deadline) return false;
      const [from, to] = range;
      if (from && d.deadline < from) return false;
      if (to && d.deadline > to) return false;
    }
    return true;
  });
}
