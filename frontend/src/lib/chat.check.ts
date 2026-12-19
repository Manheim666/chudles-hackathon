// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-nocheck -- run by node directly, which needs the .ts extension
import assert from "node:assert";
import { API, CHAT_OFFLINE, CHAT_TIMEOUT_MS, askChatbot } from "./api.ts";

const calls = [];
const reply = (status, body) => async (url, init) => {
  calls.push({ url, init });
  return { ok: status < 400, status, json: async () => body };
};

const source = { n: 1, document: "qayda.docx", title: "Təqaüd qaydaları", section: "3.1", excerpt: "Təqaüd ayda bir dəfə ödənilir." };
globalThis.fetch = reply(200, { answer: "Ayda bir dəfə [1].", found: true, sources: [source], model: "m" });
const ok = await askChatbot("Təqaüd nə vaxt verilir?");
assert.equal(calls.at(-1).url, `${API}/chat`);
assert.equal(calls.at(-1).init.method, "POST");
assert.deepStrictEqual(JSON.parse(calls.at(-1).init.body), { question: "Təqaüd nə vaxt verilir?" });
assert.equal(calls.at(-1).init.headers["Content-Type"], "application/json");
assert.ok(!("Authorization" in calls.at(-1).init.headers));
assert.ok(calls.at(-1).init.signal instanceof AbortSignal);
assert.equal(ok.found, true);
assert.deepStrictEqual(ok.sources, [source]);

globalThis.fetch = reply(200, { answer: "Rəsmi sənədlərdə bu barədə məlumat tapılmadı.", found: false, sources: [], model: "m" });
const none = await askChatbot("Hava necədir?");
assert.equal(none.found, false);
assert.equal(none.sources.length, 0);

globalThis.fetch = reply(503, { detail: "Model yüklənir, bir az gözləyin." });
await assert.rejects(askChatbot("sual"), (e) => e.message === "Model yüklənir, bir az gözləyin.");

globalThis.fetch = async () => ({ ok: false, status: 502, json: async () => { throw new SyntaxError("html"); } });
await assert.rejects(askChatbot("sual"), (e) => e.message === CHAT_OFFLINE);

globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
await assert.rejects(askChatbot("sual"), (e) => e.message === CHAT_OFFLINE);

const ctl = new AbortController();
globalThis.fetch = async (_url, init) => { ctl.abort(); init.signal.throwIfAborted(); };
await assert.rejects(askChatbot("sual", ctl.signal), (e) => e.name === "AbortError");

assert.equal(CHAT_TIMEOUT_MS, 150_000);

console.log("chat checks ok");
