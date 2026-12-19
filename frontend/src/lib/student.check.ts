// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
import assert from "node:assert";
import { initialValues, buildLetter, buildText, checkField, checkForm, dateBounds, EMPTY_PERSON, TEMPLATES } from "./student.ts";

const t = (id: string) => TEMPLATES.find((x) => x.id === id)!;
const p = { ...EMPTY_PERSON, name: "Aysel Məmmədova", studentId: "BDU-21345", faculty: "Fizika", course: "3", contact: "aysel@mail.az" };
const day = new Date(2026, 11, 19);
const file = (name: string, size = 1000) => ({ name, size }) as File;

// Person checks.
assert.deepStrictEqual(Object.keys(checkForm(t("free"), EMPTY_PERSON, {}, [])).sort(), ["contact", "course", "faculty", "name", "studentId", "subject", "text"]);
assert.deepStrictEqual(checkForm(t("free"), { ...p, contact: "+994 50 123 45 67" }, { subject: "Sual", text: "Bir neçə sözdən ibarət müraciət mətni." }, []), {});
assert.ok(checkForm(t("free"), p, { subject: "a", text: "qısa" }, []).text);
assert.ok(checkForm(t("free"), p, { subject: "a", text: "x".repeat(20) }, [file("a.exe")]).files);
assert.ok(checkForm(t("free"), p, { subject: "a", text: "x".repeat(20) }, [file("a.pdf", 11 * 1024 * 1024)]).files);
assert.ok(checkForm(t("appeal"), p, { subject: "Fizika", date: "2026-12-10", score: "abc", reason: "x".repeat(20) }, []).score);

// Every template: required fields reported when empty, none when filled; optional ones never required.
for (const tp of TEMPLATES) {
  const req = tp.fields.filter((f) => !f.optional).map((f) => f.key).sort();
  const errs = checkForm(tp, p, {}, []);
  assert.deepStrictEqual(Object.keys(errs).sort(), req, tp.id);
  const full = Object.fromEntries(tp.fields.map((f) => [f.key, (f.type === "date" ? "2026-12-19" : f.type === "number" ? String(f.range![1]) : "Kifayət qədər uzun mətn buradadır.")]));
  assert.deepStrictEqual(checkForm(tp, p, full, [], day), {}, tp.id);
  assert.ok(!buildText(tp, p, full, [], day).includes("…"), `${tp.id} leaves a blank`);
}

// Letter content.
const kesr = buildLetter(t("kesr"), p, { subject: "Riyazi analiz", semester: "3-cü semestr" }, [], day);
assert.strictEqual(kesr.to, "Fizika fakültəsinin dekanına");
assert.deepStrictEqual(kesr.from, ["Fizika fakültəsinin 3-cü kurs tələbəsi", "Aysel Məmmədova"]);
assert.strictEqual(kesr.body[0], "3-cü semestr üzrə Riyazi analiz fənnindən akademik borcum (kəsrim) var.");
assert.ok(kesr.footer.includes("Tarix: 19.12.2026"));
assert.strictEqual(buildLetter(t("complaint"), p, {}, [], day).to, "Bakı Dövlət Universitetinin rektoruna");
assert.strictEqual(buildLetter(t("free"), { ...p, faculty: "Digər" }, {}, [], day).to, "Fakültə dekanına");
const leave = buildLetter(t("leave"), p, { reason: "səhhətimlə bağlı", from: "2027-02-01", length: "1 semestr" }, [], day);
assert.strictEqual(leave.body[0], "Xahiş edirəm, səhhətimlə bağlı 01.02.2027 tarixindən 1 semestr müddətinə mənə akademik məzuniyyət verilsin.");
const txt = buildText(t("free"), p, { subject: "Kitabxana", text: "Mətn" }, ["qebz.pdf"], day);
assert.strictEqual(txt.split("\n")[0], "Tələbə müraciəti: Sərbəst müraciət — Kitabxana");
assert.ok(txt.includes("Əlavə: qebz.pdf"));
assert.strictEqual(buildText(t("kesr"), p, {}, [], day).split("\n")[0], "Tələbə müraciəti: Kəsr ərizəsi");
// Dates are checked against today (19.12.2026 here).
const f = (id: string, key: string) => t(id).fields.find((x) => x.key === key)!;
const incident = f("complaint", "date"), exam = f("appeal", "date"), leaveFrom = f("leave", "from"), score = f("appeal", "score");
assert.strictEqual(checkField(incident, "2054-03-12", day), "Gələcək tarix ola bilməz");
assert.strictEqual(checkField(incident, "3213-03-12", day), "Gələcək tarix ola bilməz");
assert.strictEqual(checkField(incident, "2026-12-20", day), "Gələcək tarix ola bilməz");
assert.strictEqual(checkField(incident, "2026-12-19", day), "");
assert.strictEqual(checkField(incident, "2024-12-19", day), "");
assert.strictEqual(checkField(incident, "2020-01-01", day), "Ən tez tarix: 19.12.2024");
assert.strictEqual(checkField(incident, "", day), "", "optional and empty is fine");
assert.strictEqual(checkField(exam, "2025-12-18", day), "Ən tez tarix: 19.12.2025");
assert.strictEqual(checkField(leaveFrom, "2027-12-20", day), "Ən gec tarix: 19.12.2027");
assert.strictEqual(checkField(leaveFrom, "2027-02-01", day), "");
assert.strictEqual(checkField(leaveFrom, "2026-02-30", day), "Tarixi yoxlayın");
assert.deepStrictEqual(dateBounds(incident, day), { min: "2024-12-19", max: "2026-12-19" });
assert.deepStrictEqual(initialValues(t("complaint"), day), {});
assert.deepStrictEqual(initialValues(t("appeal"), day), { date: "2026-12-19" });
assert.deepStrictEqual(initialValues(t("leave"), day), { from: "2026-12-19" });
assert.deepStrictEqual(initialValues(t("kesr"), day), {});
for (const tpl of TEMPLATES) for (const [k, v] of Object.entries(initialValues(tpl, day))) assert.strictEqual(checkField(tpl.fields.find((x) => x.key === k)!, v, day), "", `${tpl.id}.${k}: today is allowed`);
assert.strictEqual(checkField(score, "101", day), "0 ilə 100 arasında olmalıdır");
assert.strictEqual(checkField(score, "87", day), "");
// Keyboard mashing and odd names.
assert.strictEqual(checkField(f("dorm", "home"), "w".repeat(41), day), "Mətni yoxlayın: çox uzun söz var");
assert.strictEqual(checkField(f("dorm", "home"), "Gəncə şəhəri", day), "");
assert.ok(checkForm(t("free"), { ...p, name: "Aysel 123" }, { subject: "a", text: "x x".repeat(10) }, [], day).name);
assert.ok(!checkForm(t("free"), { ...p, name: "Şəhla Ağayeva-Qasımlı" }, { subject: "a", text: "x x".repeat(10) }, [], day).name);
console.log("student checks ok");
