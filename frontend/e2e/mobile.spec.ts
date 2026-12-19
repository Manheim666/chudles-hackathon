import { expect, test } from "@playwright/test";

const API = `http://localhost:${process.env.E2E_API_PORT ?? 8001}`;

test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

const pages = ["/login", "/send", "/", "/upload", "/admin", "/documents/first"];

for (const path of pages) {
  test(`phone width: ${path} does not scroll sideways`, async ({ page, request }) => {
    const session = await (await request.post(`${API}/auth/login`, { data: { username: "admin", password: "admin" } })).json();
    if (path !== "/login" && path !== "/send") {
      await page.addInitScript((s) => localStorage.setItem("session", JSON.stringify(s)), session);
    }
    let target = path;
    if (path === "/documents/first") {
      const docs = await (await request.get(`${API}/documents`, { headers: { Authorization: `Bearer ${session.token}` } })).json();
      target = `/documents/${docs[0].id}`;
    }
    await page.goto(target);
    await page.waitForLoadState("networkidle");
    await page.screenshot({ path: `test-results/mobile${path.replaceAll("/", "_") || "_root"}.png`, fullPage: true });
    const overflow = await page.evaluate(() => {
      const width = document.documentElement.clientWidth;
      const wide = [...document.querySelectorAll("body *")]
        .filter((el) => el.getBoundingClientRect().right > width + 1 && getComputedStyle(el).position !== "fixed")
        .slice(0, 5)
        .map((el) => `${el.tagName.toLowerCase()}.${String(el.className).split(" ")[0]} ${Math.round(el.getBoundingClientRect().right)}px`);
      return { scroll: document.documentElement.scrollWidth - width, wide };
    });
    expect(overflow.scroll, JSON.stringify(overflow.wide)).toBeLessThanOrEqual(0);
  });
}
