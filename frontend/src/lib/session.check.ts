// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
// Self-check: node --experimental-strip-types src/lib/session.check.ts
import assert from "node:assert";
import { checkCredentials, checkLogin, initials, normalize, parseSession } from "./session.ts";

const clerk = { name: "Şölə Əfəndiyeva", role: "clerk", unit: "Filologiya" };

assert.deepStrictEqual(checkLogin(clerk), {});
assert.deepStrictEqual(checkLogin({ name: "Admin İstifadəçi", role: "admin", unit: "" }), {});
assert.deepStrictEqual(Object.keys(checkLogin({ name: "Şölə", role: "clerk", unit: "" })).sort(), ["name", "unit"]);
assert.ok(checkLogin({ ...clerk, role: "department", unit: " " }).unit);
assert.ok(checkLogin({ ...clerk, role: "boss" }).role);

assert.deepStrictEqual(normalize({ name: "  Ləman   Əliyeva ", role: "admin", unit: "Hüquq" }), { name: "Ləman Əliyeva", role: "admin", unit: "" });
assert.strictEqual(initials("ilkin əliyev"), "İƏ");

assert.deepStrictEqual(parseSession(JSON.stringify(clerk)), clerk);
assert.strictEqual(parseSession(null), null);
assert.strictEqual(parseSession("{broken"), null);
assert.strictEqual(parseSession(JSON.stringify({ name: "X", role: "clerk", unit: "" })), null);
assert.deepStrictEqual(checkCredentials({ ...clerk, password: "gizli123" }), {});
assert.ok(checkCredentials({ ...clerk, password: "12345" }).password);
assert.ok(!("password" in normalize({ ...clerk, password: "gizli123" })));
console.log("session checks ok");
