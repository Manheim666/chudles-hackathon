import { expect, test, type Page } from "@playwright/test";

const OFFLINE = "Serverə qoşulmaq olmadı";
const admin = { username: "admin", name: "Sistem Admini", role: "admin", unit: "", token: "a.b.c", exp: Math.floor(Date.now() / 1000) + 3600 };

async function apiDown(page: Page, signedIn = true) {
  await page.route("http://localhost:8001/**", (r) => r.abort());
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
    await expect(page.getByText(OFFLINE).first()).toBeVisible();
  });

  test("admin settings", async ({ page }) => {
    await apiDown(page);
    await page.goto("/admin");
    await expect(page.getByText("Hədd yüklənmədi")).toBeVisible();
    await expect(page.getByRole("button", { name: "Saxla" })).toBeDisabled();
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
    await page.goto("/send");
    await page.getByLabel("Ad, soyad").fill("Test Tələbə");
    await page.getByLabel("Tələbə bileti nömrəsi").fill("AB12345");
    await page.getByLabel("Fakültə").selectOption({ index: 1 });
    await page.getByLabel("Kurs").selectOption("2");
    await page.getByLabel("E-poçt və ya telefon").fill("test@example.com");
    await page.getByRole("radio").first().click();
    await page.getByLabel("Mətn").fill("Yataqxanada otaq dəyişikliyi üçün müraciət edirəm.");
    await page.getByRole("button", { name: "Göndər", exact: true }).click();
    await expect(page.getByText(`Göndərilmədi: ${OFFLINE}`)).toBeVisible();
  });
});
