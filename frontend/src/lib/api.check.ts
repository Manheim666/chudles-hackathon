// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
import assert from "node:assert";
import { API, ApiError, MAX_UPLOAD_BYTES, NOT_SUPPORTED, OFFLINE, TOO_BIG, api, tooBig, currentDept, fmtDate, fmtLongDate, STEP_LABEL, STEPS } from "./api.ts";

assert.equal(fmtDate(null), "—");
assert.equal(fmtDate(""), "—");
assert.equal(fmtDate("2026-12-05"), "05.12.2026");
assert.equal(fmtDate("2026-12-05T09:07:00"), "05.12.2026");
assert.equal(fmtLongDate(new Date(2026, 11, 19)), "19 dekabr 2026, şənbə");

const fin = { id: 1, name: "Maliyyə departamenti", color: "#000" };
const hr = { id: 2, name: "İnsan resursları şöbəsi", color: "#111" };
assert.equal(currentDept({ assignment: { department: hr }, decision: { department: fin } }), hr);
assert.equal(currentDept({ assignment: null, decision: { department: fin } }), fin);
assert.equal(currentDept({ assignment: null, decision: null }), null);

for (const step of STEPS) assert.ok(STEP_LABEL[step], step);

const calls = [];
const reply = (status, body) => async (url, init) => {
  calls.push({ url, init });
  return { ok: status < 400, status, json: async () => body };
};

globalThis.fetch = reply(200, []);
await api.documents({ tab: "review", q: "su kəsintisi", department: undefined, urgency: "" });
assert.equal(calls.at(-1).url, `${API}/documents?tab=review&q=su+k%C9%99sintisi`);

await api.approve(7, { department_id: 3, executor_id: null, derkenar_text: "Baxın" });
assert.equal(calls.at(-1).init.method, "POST");
assert.deepStrictEqual(JSON.parse(calls.at(-1).init.body), { department_id: 3, executor_id: null, derkenar_text: "Baxın" });

globalThis.fetch = reply(200, { model_name: "router v1" });
assert.deepStrictEqual(await api.settings(), { model_name: "router v1" });
assert.equal(calls.at(-1).init.method, undefined);

globalThis.fetch = reply(401, { detail: "İstifadəçi adı və ya şifrə yanlışdır" });
await assert.rejects(api.login("admin", "x"), (e) => e instanceof ApiError && e.status === 401 && e.message === "İstifadəçi adı və ya şifrə yanlışdır");

globalThis.fetch = reply(422, { detail: [{ loc: ["body", "password"], msg: "Field required" }] });
await assert.rejects(api.login("admin", ""), (e) => e.status === 422 && e.message.includes("Field required"));

globalThis.fetch = async () => ({ ok: false, status: 502, json: async () => { throw new SyntaxError("html"); } });
await assert.rejects(api.stats(), (e) => e.status === 502 && e.message === "Xəta 502");

globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
await assert.rejects(api.document(1), (e) => e instanceof ApiError && e.status === 0 && e.message === OFFLINE);

globalThis.fetch = async (url, init) => { calls.push({ url, init }); return { ok: true, status: 204, json: async () => { throw new SyntaxError("empty"); } }; };
assert.equal(await api.discard(9), undefined);
assert.equal(calls.at(-1).url, `${API}/documents/9`);
assert.equal(calls.at(-1).init.method, "DELETE");

globalThis.fetch = reply(200, { id: 9, status: "pending_review", error: "İşləmə dayandırıldı" });
assert.equal((await api.cancel(9)).error, "İşləmə dayandırıldı");
assert.equal(calls.at(-1).url, `${API}/documents/9/cancel`);
assert.equal(calls.at(-1).init.method, "POST");

globalThis.fetch = reply(405, { detail: "Method Not Allowed" });
await assert.rejects(api.cancel(9), (e) => e.status === 405 && e.message === NOT_SUPPORTED);
await assert.rejects(api.discard(9), (e) => e.status === 405 && e.message === NOT_SUPPORTED);
globalThis.fetch = reply(404, { detail: "Sənəd tapılmadı" });
await assert.rejects(api.cancel(9), (e) => e.status === 404 && e.message === "Sənəd tapılmadı");
await assert.rejects(api.discard(9), (e) => e.status === 404 && e.message === "Sənəd tapılmadı");
globalThis.fetch = reply(409, { detail: "Document is not processing" });
await assert.rejects(api.cancel(9), (e) => e.status === 409 && /dayandırmaq mümkün deyil/.test(e.message));

globalThis.fetch = reply(413, { detail: "Fayl 20 MB-dan böyük olmamalıdır" });
await assert.rejects(api.upload(new FormData()), (e) => e.status === 413 && e.message === TOO_BIG);
assert.equal(tooBig({ size: MAX_UPLOAD_BYTES }), false);
assert.equal(tooBig({ size: MAX_UPLOAD_BYTES + 1 }), true);
assert.equal(TOO_BIG, "Fayl 10 MB-dan böyük ola bilməz.");

console.log("api checks ok");
