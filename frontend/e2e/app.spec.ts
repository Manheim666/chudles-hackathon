import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const API = `http://localhost:${process.env.E2E_API_PORT ?? 8001}`;

async function staff(request: APIRequestContext) {
  const session = await (await request.post(`${API}/auth/login`, { data: { username: "admin", password: "admin" } })).json();
  return { Authorization: `Bearer ${session.token}` };
}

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

async function login(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("İstifadəçi adı").fill(username);
  await page.getByLabel("Şifrə").fill(password);
  await page.getByRole("button", { name: "Daxil ol" }).click();
  await expect(page.getByRole("heading", { name: "Gələn sənədlər" })).toBeVisible();
}

test("signed-out visitor is sent to the login page", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("button", { name: "Daxil ol" })).toBeVisible();
});

test("wrong password shows an error and stays on login", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Daxil ol" }).click();
  await expect(page.getByText("İstifadəçi adını və şifrəni yazın")).toBeVisible();
  await page.getByLabel("İstifadəçi adı").fill("admin");
  await page.getByLabel("Şifrə").fill("yanlış");
  await page.getByRole("button", { name: "Daxil ol" }).click();
  await expect(page.getByText("İstifadəçi adı və ya şifrə yanlışdır")).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test("clerk sees the inbox but not the admin panel", async ({ page }) => {
  await login(page, "filologiya", "filol123");
  await expect(page.getByText("Filologiya fakültəsi")).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin paneli" })).toHaveCount(0);
  await page.goto("/admin");
  await expect(page.getByText("Bu səhifə yalnız admin üçündür")).toBeVisible();
});

test("admin opens the analysis tab with real numbers", async ({ page }) => {
  await login(page, "admin", "admin");
  await page.getByRole("link", { name: "Admin paneli" }).click();
  await page.getByRole("tab", { name: "Analiz" }).click();
  await expect(page.getByText("Daxil olan")).toBeVisible();
  await expect(page.getByText("Son tarixi keçən və yaxınlaşan")).toBeVisible();
  await expect(page.getByText("Statistika serverdən gəlmədi")).toHaveCount(0);

  const firstDay = page.locator(".daybar").first();
  await firstDay.hover();
  await expect(page.getByRole("tooltip")).toContainText("AI");
  await page.getByRole("button", { name: "Cədvəl" }).click();
  await expect(page.getByRole("columnheader", { name: "Cəmi" })).toBeVisible();
  await page.getByRole("button", { name: "Qrafik" }).click();
  await expect(page.locator(".daybar").first()).toBeVisible();

  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/admin#analytics$/);
});

test("pasted letter is queued and lands in review when the model is down", async ({ page, request }) => {
  await login(page, "umumi", "umumi123");
  await page.getByLabel("Əsas menyu").getByRole("link", { name: "Yeni sənəd" }).click();
  const marker = `E2E yoxlama məktubu ${Date.now()}`;
  await page.getByLabel("Məktubun mətni").fill(`${marker}\nYataqxanada istilik yoxdur, təcili baxın.`);
  await page.getByRole("button", { name: "Əlavə et" }).click();
  await expect.poll(async () => {
    const docs = await (await request.get(`${API}/documents`, { params: { q: marker }, headers: await staff(request) })).json();
    return docs[0]?.status;
  }, { timeout: 20_000 }).toBe("pending_review");
});

test("clerk sends a waiting letter to a department and takes it back", async ({ page, request }) => {
  const waiting = (await (await request.get(`${API}/documents`, { params: { tab: "review" }, headers: await staff(request) })).json())
    .find((d: { status: string; decision: unknown }) => d.status === "pending_review" && d.decision);
  await login(page, "umumi", "umumi123");
  await page.goto(`/documents/${waiting.id}`);
  const send = page.getByRole("button", { name: /^Göndər:/ });
  await expect(send).toBeEnabled();
  await send.click();
  await expect.poll(async () => (await (await request.get(`${API}/documents/${waiting.id}`, { headers: await staff(request) })).json()).status).toBe("sent");

  await page.goto(`/documents/${waiting.id}`);
  await page.getByRole("button", { name: "Səhvdir? Geri qaytar" }).click();
  await expect.poll(async () => (await (await request.get(`${API}/documents/${waiting.id}`, { headers: await staff(request) })).json()).status).toBe("pending_review");
});

test("files chosen on the upload page are sent and processed", async ({ page, request }) => {
  await login(page, "umumi", "umumi123");
  await page.getByLabel("Əsas menyu").getByRole("link", { name: "Yeni sənəd" }).click();
  const name = `e2e-${Date.now()}`;
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Fayl seç" }).click();
  await (await chooser).setFiles([
    { name: `${name}-1.txt`, mimeType: "text/plain", buffer: Buffer.from("Hörmətli rektor, dərs cədvəli haqqında məlumat verməyinizi xahiş edirəm.") },
    { name: `${name}-2.txt`, mimeType: "text/plain", buffer: Buffer.from("Yataqxanada istilik sistemi işləmir, təcili baxın.") },
  ]);
  await expect(page.getByText(`${name}-1.txt`)).toBeVisible();
  await expect(page.getByText(`${name}-2.txt`)).toBeVisible();
  await expect(page.getByText("Əlavə olunmadı")).toHaveCount(0);
  await expect.poll(async () => {
    const docs = await (await request.get(`${API}/documents`, { params: { q: name }, headers: await staff(request) })).json();
    return docs.filter((d: { status: string }) => d.status !== "processing").length;
  }, { timeout: 20_000 }).toBe(2);
});

test("a file dropped anywhere on the upload page is sent", async ({ page }) => {
  await login(page, "umumi", "umumi123");
  await page.getByLabel("Əsas menyu").getByRole("link", { name: "Yeni sənəd" }).click();
  const name = `e2e-drop-${Date.now()}.txt`;
  const dataTransfer = await page.evaluateHandle((n) => {
    const dt = new DataTransfer();
    dt.items.add(new File(["Hörmətli rektor, imtahan cədvəli haqqında məlumat verin."], n, { type: "text/plain" }));
    return dt;
  }, name);
  const sent = page.waitForResponse((r) => r.url().endsWith("/documents") && r.request().method() === "POST");
  await page.getByRole("heading", { name: "Yeni sənəd" }).dispatchEvent("dragenter", { dataTransfer });
  await page.getByRole("heading", { name: "Yeni sənəd" }).dispatchEvent("dragover", { dataTransfer });
  await page.getByRole("heading", { name: "Yeni sənəd" }).dispatchEvent("drop", { dataTransfer });
  expect((await sent).status()).toBe(200);
  await expect(page.getByText(name)).toBeVisible();
});

test("sign out returns to login", async ({ page }) => {
  await login(page, "admin", "admin");
  await page.getByRole("button", { name: "Çıxış" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test("student request form checks fields, then sends", async ({ page, request }) => {
  await page.goto("/send");
  await page.getByRole("button", { name: /Şikayət/ }).click();
  await page.getByRole("button", { name: "Göndər", exact: true }).click();
  await expect(page.getByText("Ad və soyadınızı yazın")).toBeVisible();

  const topic = `E2E şikayət ${Date.now()}`;
  await fillComplaint(page, topic);
  await page.getByRole("button", { name: "Göndər", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Müraciətiniz qəbul edildi" })).toBeVisible();
  const docs = await (await request.get(`${API}/documents`, { params: { q: topic }, headers: await staff(request) })).json();
  expect(docs).toHaveLength(1);
});

test("student attaches a file to a request and both reach the server", async ({ page }) => {
  await fillComplaint(page, "istilik");
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("button", { name: "Fayl seçin" }).click();
  await (await chooser).setFiles({ name: "arayis.txt", mimeType: "text/plain", buffer: Buffer.from("Tibbi arayış: tələbə xəstə olub.") });
  await expect(page.locator(".st-files li")).toHaveCount(1);
  await expect(page.locator(".st-paper")).toContainText("arayis.txt");
  await page.getByRole("button", { name: "Göndər" }).click();
  await expect(page.getByText("1 əlavə sənəd göndərildi.")).toBeVisible();
});
