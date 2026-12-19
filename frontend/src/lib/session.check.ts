// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
// Self-check: node --experimental-strip-types src/lib/session.check.ts
import assert from "node:assert";
import { initials, isExpired, parseSession } from "./session.ts";

const inAnHour = Math.floor(Date.now() / 1000) + 3600;
const clerk = { username: "filologiya", name: "Kargüzar Filologiya", role: "clerk", unit: "Filologiya fakültəsi", token: "a.b.c", exp: inAnHour };
const admin = { username: "admin", name: "Sistem Admini", role: "admin", unit: "", token: "a.b.c", exp: inAnHour };

assert.deepStrictEqual(parseSession(JSON.stringify(clerk)), clerk);
assert.deepStrictEqual(parseSession(JSON.stringify(admin)), admin);
assert.strictEqual(parseSession(null), null);
assert.strictEqual(parseSession("{broken"), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, unit: "" })), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, role: "department" })), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, token: "" })), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, exp: undefined })), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, exp: Math.floor(Date.now() / 1000) - 1 })), null);

assert.strictEqual(isExpired(clerk), false);
assert.strictEqual(isExpired(clerk, inAnHour * 1000), true);

assert.strictEqual(initials("ilkin əliyev"), "İƏ");
console.log("session checks ok");
