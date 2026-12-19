// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
// Self-check: node --experimental-strip-types src/lib/queue.check.ts
import assert from "node:assert";
import { byDeadlineThenConfidence } from "./queue.ts";

const doc = (id, deadline, confidence) => ({ id, deadline, decision: confidence === undefined ? null : { confidence } });
const order = (docs) => [...docs].sort(byDeadlineThenConfidence).map((d) => d.id);

assert.deepStrictEqual(order([doc(1, "2026-12-30", 0.4), doc(2, "2026-12-20", 0.9), doc(3, null, 0.1)]), [2, 1, 3]);
assert.deepStrictEqual(order([doc(1, "2026-12-20", 0.9), doc(2, "2026-12-20", 0.6), doc(3, "2026-12-20")]), [3, 2, 1]);
assert.deepStrictEqual(order([doc(1, null, 0.8), doc(2, null, 0.3)]), [2, 1]);
console.log("queue checks ok");
