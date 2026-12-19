// Student request templates: the fields each one asks for, the formal letter (ərizə) built
// from them, validation, and the text sent to POST /documents.

// Same list the backend accepts (backend/app/routers/documents.py ALLOWED).
export const EXTS = [".pdf", ".jpg", ".jpeg", ".png", ".webp", ".docx", ".txt"];
export const MAX_MB = 10;
// Azerbaijani ordinal suffix: 1-ci, 3-cü, 6-cı, 8-ci.
const ORD: Record<number, string> = { 1: "ci", 2: "ci", 3: "cü", 4: "cü", 5: "ci", 6: "cı", 7: "ci", 8: "ci" };
export const ordinal = (n: number | string) => `${n}-${ORD[Number(n)] ?? "ci"}`;

export type Person = { name: string; studentId: string; faculty: string; course: string; contact: string };
export const EMPTY_PERSON: Person = { name: "", studentId: "", faculty: "", course: "", contact: "" };

export type Field = {
  key: string;
  label: string;
  type: "text" | "textarea" | "date" | "number";
  optional?: boolean;
  placeholder?: string;
  /** date: allowed window in days from today, e.g. [-730, 0] = last two years, not future. */
  days?: [number, number];
  /** number: allowed range. */
  range?: [number, number];
};
type V = Record<string, string>;

export type Template = {
  id: string;
  title: string;
  hint: string;
  icon: string;
  to: "dean" | "rector";
  heading: string;
  fields: Field[];
  body: (v: V) => string[];
};


/** yyyy-mm-dd from <input type="date"> as dd.mm.yyyy. */
export const fmtDay = (iso: string) => (/^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso.split("-").reverse().join(".") : iso);
const opt = (label: string, value: string | undefined) => (value?.trim() ? [`${label}: ${value.trim()}`] : []);

export const TEMPLATES: Template[] = [
  {
    id: "complaint", title: "Şikayət", hint: "Müəllim, tədris, yataqxana və ya xidmət barədə", icon: "alert",
    to: "rector", heading: "ŞİKAYƏT ƏRİZƏSİ",
    fields: [
      { key: "topic", label: "Nə ilə bağlıdır", type: "text", placeholder: "məs.: tədris prosesi" },
      { key: "date", label: "Hadisənin tarixi", type: "date", optional: true, days: [-730, 0] },
      { key: "details", label: "Nə baş verib", type: "textarea", placeholder: "Baş verənləri ardıcıl yazın: kim, harada, nə vaxt." },
      { key: "want", label: "Nə gözləyirsiniz", type: "text", optional: true, placeholder: "Məsələn: imtahanın yenidən təşkili" },
    ],
    body: (v) => [
      `Sizə ${v.topic || "…"} ilə bağlı şikayətimi bildirirəm.`,
      ...(v.date ? [`Hadisə ${fmtDay(v.date)} tarixində baş verib.`] : []),
      v.details?.trim() || "…",
      "Xahiş edirəm, məsələni araşdırıb lazımi tədbir görəsiniz.",
      ...opt("Gözlədiyim nəticə", v.want),
    ],
  },
  {
    id: "kesr", title: "Kəsr ərizəsi", hint: "Akademik borcu ləğv etmək üçün təkrar imtahan", icon: "book",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "subject", label: "Fənnin adı", type: "text", placeholder: "Məsələn: Riyazi analiz" },
      { key: "semester", label: "Semestr", type: "text", placeholder: "məs.: 3-cü semestr" },
      { key: "teacher", label: "Fənn müəllimi", type: "text", optional: true },
      { key: "reason", label: "Səbəb", type: "textarea", optional: true, placeholder: "Kəsrin səbəbini qısa yazın (istəyə görə)." },
    ],
    body: (v) => [
      `${v.semester || "…"} üzrə ${v.subject?.trim() || "…"} fənnindən akademik borcum (kəsrim) var.`,
      ...(v.reason?.trim() ? [v.reason.trim()] : []),
      "Xahiş edirəm, kəsrin ləğvi üçün məni təkrar imtahana buraxasınız.",
      ...opt("Fənn müəllimi", v.teacher),
    ],
  },
  {
    id: "certificate", title: "Arayış", hint: "Təhsil aldığınızı təsdiq edən və digər arayışlar", icon: "doc",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "kind", label: "Arayışın növü", type: "text", placeholder: "məs.: təhsil aldığımı təsdiq edən" },
      { key: "where", label: "Harada təqdim olunacaq", type: "text", placeholder: "Məsələn: Hərbi komissarlıq" },
      { key: "copies", label: "Nüsxə sayı", type: "number", range: [1, 5] },
    ],
    body: (v) => [
      `Xahiş edirəm, mənə ${v.kind || "…"} arayış verilsin.`,
      `Arayış təqdim olunacaq yer: ${v.where?.trim() || "…"}.`,
      `Nüsxə sayı: ${v.copies || "1"}.`,
    ],
  },
  {
    id: "dorm", title: "Yataqxana", hint: "Yataqxanada yer ayrılması", icon: "users",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "home", label: "Daimi yaşayış yeri", type: "text", placeholder: "Məsələn: Gəncə şəhəri" },
      { key: "year", label: "Tədris ili", type: "text", placeholder: "məs.: 2026/2027" },
      { key: "group", label: "Güzəştli kateqoriya", type: "text", optional: true, placeholder: "məs.: Şəhid ailəsinin üzvü" },
    ],
    body: (v) => [
      `Daimi yaşayış yerim: ${v.home?.trim() || "…"}.`,
      `Xahiş edirəm, ${v.year || "…"} tədris ili üçün mənə universitet yataqxanasında yer ayrılsın.`,
      ...(v.group && v.group !== "Yoxdur" ? [`Aid olduğum güzəştli kateqoriya: ${v.group}.`] : []),
    ],
  },
  {
    id: "leave", title: "Akademik məzuniyyət", hint: "Təhsilə müvəqqəti fasilə", icon: "cap",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "reason", label: "Səbəb", type: "text", placeholder: "məs.: səhhətimlə bağlı" },
      { key: "from", label: "Başlanğıc tarixi", type: "date", days: [-30, 365] },
      { key: "length", label: "Müddət", type: "text", placeholder: "məs.: 1 semestr" },
      { key: "details", label: "Əlavə izah", type: "textarea", optional: true },
    ],
    body: (v) => [
      `Xahiş edirəm, ${v.reason || "…"} ${v.from ? fmtDay(v.from) : "…"} tarixindən ${v.length || "…"} müddətinə mənə akademik məzuniyyət verilsin.`,
      ...(v.details?.trim() ? [v.details.trim()] : []),
    ],
  },
  {
    id: "appeal", title: "İmtahan nəticəsinə etiraz", hint: "İmtahan işinin yenidən yoxlanılması", icon: "eye",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "subject", label: "Fənnin adı", type: "text" },
      { key: "date", label: "İmtahan tarixi", type: "date", days: [-365, 0] },
      { key: "score", label: "Aldığınız bal", type: "number", range: [0, 100] },
      { key: "reason", label: "Niyə razı deyilsiniz", type: "textarea" },
    ],
    body: (v) => [
      `${v.date ? fmtDay(v.date) : "…"} tarixində keçirilmiş ${v.subject?.trim() || "…"} fənni üzrə imtahanda ${v.score || "…"} bal almışam. Nəticə ilə razı deyiləm.`,
      v.reason?.trim() || "…",
      "Xahiş edirəm, imtahan işim yenidən yoxlanılsın.",
    ],
  },
  {
    id: "free", title: "Sərbəst müraciət", hint: "Şablona uyğun gəlməyən hər şey", icon: "mail",
    to: "dean", heading: "ƏRİZƏ",
    fields: [
      { key: "subject", label: "Mövzu", type: "text" },
      { key: "text", label: "Mətn", type: "textarea", placeholder: "Müraciətinizi yazın." },
    ],
    body: (v) => [v.text?.trim() || "…"],
  },
];

export type Letter = { to: string; from: string[]; heading: string; body: string[]; footer: string[] };

export function buildLetter(t: Template, p: Person, v: V, files: string[], today: Date): Letter {
  const fac = p.faculty && p.faculty !== "Digər" ? p.faculty : "";
  const to = t.to === "rector" ? "Bakı Dövlət Universitetinin rektoruna" : fac ? `${fac} fakültəsinin dekanına` : "Fakültə dekanına";
  const year = p.course ? `${ordinal(p.course)} kurs tələbəsi` : "… kurs tələbəsi";
  const d = (n: number) => String(n).padStart(2, "0");
  return {
    to,
    from: [fac ? `${fac} fakültəsinin ${year}` : year, p.name.trim() || "…"],
    heading: t.heading,
    body: t.body(v),
    footer: [
      ...(files.length ? [`Əlavə: ${files.join(", ")}`] : []),
      `Tələbə bileti: ${p.studentId.trim() || "…"}`,
      `Əlaqə: ${p.contact.trim() || "…"}`,
      `Tarix: ${d(today.getDate())}.${d(today.getMonth() + 1)}.${today.getFullYear()}`,
    ],
  };
}

export const letterText = (l: Letter) => [l.to, ...l.from, "", l.heading, "", ...l.body, "", ...l.footer].join("\n");

/** First line becomes the document title on the admin side. */
export function buildText(t: Template, p: Person, v: V, files: string[], today: Date): string {
  const extra = t.id === "free" ? v.subject?.trim() : "";
  return `Tələbə müraciəti: ${t.title}${extra ? ` — ${extra}` : ""}\n\n${letterText(buildLetter(t, p, v, files, today))}`;
}

export type Errors = Record<string, string>;

const DAY = 86_400_000;
const isoDay = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const midnight = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());

/** Required date fields start at today; optional ones stay blank so the letter does not claim a date the student never chose. */
export function initialValues(t: Template, today: Date): V {
  return Object.fromEntries(t.fields.filter((f) => f.type === "date" && !f.optional).map((f) => [f.key, isoDay(today)]));
}

const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

/** min/max for <input type="date"> so the picker offers only allowed days. */
export function dateBounds(f: Field, today: Date): { min?: string; max?: string } {
  if (!f.days) return {};
  return { min: isoDay(addDays(today, f.days[0])), max: isoDay(addDays(today, f.days[1])) };
}

// A "word" this long is keyboard mashing, not Azerbaijani (long real words stay under ~25 letters).
const MAX_WORD = 40;

/** Error for one template field, or "" when the value is fine. */
export function checkField(f: Field, raw: string | undefined, today: Date): string {
  const val = (raw ?? "").trim();
  if (!val) return f.optional ? "" : f.type === "date" ? "Seçin" : "Doldurun";
  if (f.type === "textarea" && val.length < 15) return "Bir neçə cümlə ilə yazın";
  if ((f.type === "text" || f.type === "textarea") && val.split(/\s+/).some((w) => w.length > MAX_WORD)) return "Mətni yoxlayın: çox uzun söz var";
  if (f.type === "number") {
    if (!/^\d{1,3}$/.test(val)) return "Rəqəm yazın";
    if (f.range && (Number(val) < f.range[0] || Number(val) > f.range[1])) return `${f.range[0]} ilə ${f.range[1]} arasında olmalıdır`;
  }
  if (f.type === "date") {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(val);
    const d = m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
    if (!d || d.getMonth() !== +m![2] - 1) return "Tarixi yoxlayın";
    if (f.days) {
      const diff = Math.round((d.getTime() - midnight(today).getTime()) / DAY);
      if (diff > f.days[1]) return f.days[1] === 0 ? "Gələcək tarix ola bilməz" : `Ən gec tarix: ${fmtDay(dateBounds(f, today).max!)}`;
      if (diff < f.days[0]) return `Ən tez tarix: ${fmtDay(dateBounds(f, today).min!)}`;
    }
  }
  return "";
}

const NAME = /^[A-Za-zƏəÇçĞğIıİiÖöŞşÜü' -]+$/;

export function checkForm(t: Template, p: Person, v: V, files: File[], today: Date = new Date()): Errors {
  const e: Errors = {};
  const name = p.name.trim();
  if (name.split(/\s+/).length < 2) e.name = "Ad və soyadınızı yazın";
  else if (!NAME.test(name) || name.length > 60) e.name = "Ad yalnız hərflərdən ibarət olmalıdır";
  if (!/^[A-Za-z0-9-]{4,20}$/.test(p.studentId.trim())) e.studentId = "Tələbə bileti nömrəsini yoxlayın";
  if (!p.faculty.trim()) e.faculty = "Fakültəni yazın";
  if (!/^[1-6]$/.test(p.course.trim())) e.course = "Kursu 1-6 rəqəmi ilə yazın";
  const c = p.contact.trim();
  if (!/^\S+@\S+\.\S+$/.test(c) && !/^\+?[\d\s()-]{9,}$/.test(c)) e.contact = "E-poçt və ya telefon nömrəsi yazın";
  for (const f of t.fields) {
    const msg = checkField(f, v[f.key], today);
    if (msg) e[f.key] = msg;
  }
  const bad = files.find((x) => !EXTS.some((ext) => x.name.toLowerCase().endsWith(ext)) || x.size > MAX_MB * 1024 * 1024);
  if (bad) e.files = `${bad.name}: yalnız PDF, Word, şəkil və ya TXT, ${MAX_MB} MB-dan kiçik`;
  return e;
}
