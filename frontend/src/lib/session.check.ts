// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
// Self-check: node --experimental-strip-types src/lib/session.check.ts
import assert from "node:assert";
import { initials, login, parseSession } from "./session.ts";

const admin = login("admin", "admin123");
assert.deepStrictEqual(admin, { username: "admin", name: "Sistem Admini", role: "admin", unit: "" });

const clerk = login("  Filologiya ", "filol123");
assert.strictEqual(clerk.role, "clerk");
assert.strictEqual(clerk.unit, "Filologiya fakültəsi");
assert.ok(!("password" in clerk));

assert.strictEqual(login("admin", "wrong"), null);
assert.strictEqual(login("nobody", "admin123"), null);
assert.strictEqual(login("", ""), null);

assert.deepStrictEqual(parseSession(JSON.stringify(clerk)), clerk);
assert.strictEqual(parseSession(null), null);
assert.strictEqual(parseSession("{broken"), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, unit: "" })), null);
assert.strictEqual(parseSession(JSON.stringify({ ...clerk, role: "department" })), null);

assert.strictEqual(initials("ilkin əliyev"), "İƏ");
console.log("session checks ok");
