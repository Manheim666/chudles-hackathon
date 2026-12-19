// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
// Self-check: node --experimental-strip-types src/lib/student.check.ts
import assert from "node:assert";
import { buildText, checkForm, EMPTY } from "./student.ts";

const ok = { ...EMPTY, name: "Aysel Məmmədova", studentId: "BDU-21345", faculty: "Fizika", course: "3", contact: "aysel@mail.az", type: "Arayış", message: "Hərbi komissarlıq üçün arayış lazımdır." };
const file = (name: string, size = 1000) => ({ name, size }) as File;

assert.deepStrictEqual(checkForm(ok, []), {});
assert.deepStrictEqual(checkForm({ ...ok, contact: "+994 50 123 45 67" }, []), {});
assert.deepStrictEqual(Object.keys(checkForm(EMPTY, [])).sort(), ["contact", "course", "faculty", "message", "name", "studentId", "type"]);
assert.ok(checkForm(ok, [file("a.exe")]).files);
assert.ok(checkForm(ok, [file("a.pdf", 11 * 1024 * 1024)]).files);
assert.ok(!checkForm(ok, [file("Scan.JPG")]).files);

const t = buildText({ ...ok, subject: "Hərbi arayış" }, [file("bilet.pdf")]);
assert.strictEqual(t.split("\n")[0], "Tələbə müraciəti: Arayış — Hərbi arayış");
assert.ok(t.includes("Fakültə: Fizika, 3-cü kurs"));
assert.ok(t.includes("Əlavə fayllar: bilet.pdf"));
assert.ok(t.endsWith("\n\nHərbi komissarlıq üçün arayış lazımdır."));
assert.ok(!buildText(ok, []).includes("Əlavə fayllar"));
console.log("student checks ok");
