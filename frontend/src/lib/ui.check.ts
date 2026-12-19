// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
import assert from "node:assert";
import { confidenceText, countdown, deptIcon, fileKind } from "./ui.ts";

const today = new Date(2026, 11, 19, 15, 30);
const level = (deadline) => countdown(deadline, today);

assert.deepStrictEqual(level("2026-12-17"), { level: "late", main: "2 gün gecikib", sub: "17.12.2026" });
assert.deepStrictEqual(level("2026-12-19"), { level: "late", main: "Bu gün", sub: "19.12.2026" });
assert.deepStrictEqual(level("2026-12-20"), { level: "soon", main: "Sabah", sub: "20.12.2026" });
assert.equal(level("2026-12-22").level, "soon");
assert.equal(level("2026-12-22").main, "3 gün qalıb");
assert.equal(level("2026-12-23").level, "ok");
assert.equal(level("2027-01-02").main, "14 gün qalıb");
assert.equal(countdown("2027-03-29", new Date(2027, 2, 27, 23, 59)).main, "2 gün qalıb");

const file = (original_filename) => fileKind({ original_filename });
assert.equal(file("Məktub.PDF").kind, "pdf");
assert.equal(file("a.docx").kind, "doc");
assert.equal(file("skan.JPEG").kind, "img");
assert.equal(file("poçt.eml").kind, "mail");
assert.equal(file(null).kind, "txt");
assert.equal(file("adsız").kind, "txt");

assert.equal(deptIcon("heç bir şöbə"), "grid");
assert.equal(deptIcon("İnsan resursları şöbəsi"), "users");
assert.equal(deptIcon("MALIYYE"), "coins");
assert.equal(confidenceText(0.936, "classifier"), "Əminlik 94% · təsnifatçı");
assert.equal(confidenceText(0.5, "llm"), "Əminlik 50% · dil modeli");
assert.equal(confidenceText(0.8, undefined), "Əminlik 80%");
console.log("ui checks ok");
