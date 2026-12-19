import { expect, test, type Page } from "@playwright/test";

async function fillComplaint(page: Page, topic: string) {
  await page.goto("/send");
  await page.getByRole("button", { name: /Şikayət/ }).click();
  await page.getByLabel("Ad, soyad").fill("Test Tələbə");
  await page.getByLabel("Tələbə bileti nömrəsi").fill("AB12345");
  await page.getByLabel("Fakültə").fill("Fizika");
  await page.getByLabel("Kurs").fill("2");
  await page.getByLabel("E-poçt və ya telefon").fill("test@example.com");
  await page.getByLabel("Nə ilə bağlıdır").fill(topic);
  await page.getByLabel("Nə baş verib").fill("Yataqxanada istilik sistemi bir həftədir işləmir.");
}

const OFFLINE = "Serverə qoşulmaq olmadı";
const admin = { username: "admin", name: "Sistem Admini", role: "admin", unit: "", token: "a.b.c", exp: Math.floor(Date.now() / 1000) + 3600 };

async function apiDown(page: Page, signedIn = true) {
  await page.route(`http://localhost:${process.env.E2E_API_PORT ?? 8001}/**`, (r) => r.abort());
  if (signedIn) await page.addInitScript((s) => localStorage.setItem("session", JSON.stringify(s)), admin);
}

test.describe("API unreachable: every page explains itself", () => {
  test.afterEach(async ({ page }) => {
    await expect(page.locator("main")).not.toContainText("Failed to fetch");
  });

  test("inbox", async ({ page }) => {
    await apiDown(page);
    await page.goto("/");
    await expect(page.getByText("Siyahı açılmadı")).toBeVisible();
  });

  test("document page", async ({ page }) => {
    await apiDown(page);
    await page.goto("/documents/1");
    await expect(page.getByText("Sənəd açılmadı")).toBeVisible();
    await expect(page.getByText(OFFLINE)).toHaveCount(1);
  });

  test("admin settings", async ({ page }) => {
    await apiDown(page);
    await page.goto("/admin");
    await page.getByRole("tab", { name: "Tənzimləmələr" }).click();
    await expect(page.getByText("Avtomatik yönləndirmə")).toBeVisible();
    await expect(page.getByRole("button", { name: "Saxla" })).toHaveCount(0);
  });

  test("upload", async ({ page }) => {
    await apiDown(page);
    await page.goto("/upload");
    await page.getByLabel("Məktubun mətni").fill("Serversiz yoxlama məktubu");
    await page.getByRole("button", { name: "Əlavə et" }).click();
    await expect(page.getByText(OFFLINE).first()).toBeVisible();
  });

  test("login", async ({ page }) => {
    await apiDown(page, false);
    await page.goto("/login");
    await page.getByLabel("İstifadəçi adı").fill("admin");
    await page.getByLabel("Şifrə").fill("admin");
    await page.getByRole("button", { name: "Daxil ol" }).click();
    await expect(page.getByText(OFFLINE)).toBeVisible();
  });

  test("student form", async ({ page }) => {
    await apiDown(page, false);
    await fillComplaint(page, "Serversiz şikayət");
    await page.getByRole("button", { name: "Göndər", exact: true }).click();
    await expect(page.getByText(`Göndərilmədi: ${OFFLINE}`)).toBeVisible();
  });
});
