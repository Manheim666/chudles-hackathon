// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
import assert from "node:assert";
import { deadlineRange, EMPTY_FILTER, filterDocs, isFiltering } from "./docfilter.ts";

const today = new Date(2026, 11, 19);
const doc = (id, title, deadline, sender = null) => ({ id, title, sender, intake_number: `DX-${1000 + id}`, deadline });
const docs = [
  doc(1, "İmtahan sessiyasının cədvəlinin təsdiqi", "2026-12-23", "Tədris-metodiki şura"),
  doc(2, "Ezamiyyət xərclərinin ödənilməsi", "2026-12-19", "Samir Rzayev"),
  doc(3, "Təqaüd fonduna ianə haqqında", "2027-01-08", "Universitetin Himayəçilər Şurası"),
  doc(4, "Auditoriyada proyektorun nasazlığı", "2026-12-15", "Tofiq Əhmədov"),
  doc(5, "Qrant müqaviləsi", null, "AzərElm İnkişaf Fondu"),
  doc(6, "Dərs cədvəli", "2026-12-20", null),
];
const ids = (f) => filterDocs(docs, { ...EMPTY_FILTER, ...f }, today).map((d) => d.id);

assert.deepStrictEqual(ids({}), [1, 2, 3, 4, 5, 6]);
assert.deepStrictEqual(ids({ q: "imtahan" }), [1]);
assert.deepStrictEqual(ids({ q: "  SAMİR  " }), [2]);
assert.deepStrictEqual(ids({ q: "dx-1003" }), [3]);
assert.deepStrictEqual(ids({ q: "azərelm" }), [5]);
assert.deepStrictEqual(ids({ q: "cədvəl" }), [1, 6]);
assert.deepStrictEqual(ids({ q: "cədvəl təsdiq" }), [1]);
assert.deepStrictEqual(ids({ q: "yoxdur" }), []);

assert.deepStrictEqual(ids({ preset: "today" }), [2]);
assert.deepStrictEqual(ids({ preset: "3days" }), [2, 6]);
assert.deepStrictEqual(ids({ preset: "week" }), [2, 6]);
assert.deepStrictEqual(ids({ preset: "overdue" }), [4]);
assert.deepStrictEqual(ids({ preset: "custom", from: "2026-12-20", to: "2026-12-31" }), [1, 6]);
assert.deepStrictEqual(ids({ preset: "custom", from: "2027-01-01" }), [3]);
assert.deepStrictEqual(ids({ preset: "custom", to: "2026-12-19" }), [2, 4]);
assert.deepStrictEqual(ids({ preset: "custom" }), [1, 2, 3, 4, 5, 6]);
assert.deepStrictEqual(ids({ q: "cədvəl", preset: "3days" }), [6]);

assert.deepStrictEqual(deadlineRange({ ...EMPTY_FILTER, preset: "week" }, new Date(2026, 11, 20)), ["2026-12-20", "2026-12-20"]);
assert.deepStrictEqual(deadlineRange({ ...EMPTY_FILTER, preset: "week" }, new Date(2026, 11, 21)), ["2026-12-21", "2026-12-27"]);
assert.deepStrictEqual(deadlineRange({ ...EMPTY_FILTER, preset: "3days" }, new Date(2026, 11, 30)), ["2026-12-30", "2027-01-02"]);
assert.equal(isFiltering(EMPTY_FILTER), false);
assert.equal(isFiltering({ ...EMPTY_FILTER, q: "  " }), false);
assert.equal(isFiltering({ ...EMPTY_FILTER, preset: "overdue" }), true);

console.log("docfilter checks ok");
