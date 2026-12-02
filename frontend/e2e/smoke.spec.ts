import { expect, test } from "@playwright/test";
import path from "node:path";

const FIXTURE = path.join(__dirname, "fixture-nevera.jpg");

test("landing loads and links to the app", async ({ page }) => {
  await page.goto("/es");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("ya tengo");
  await page.getByRole("link", { name: /Probar ahora/ }).first().click();
  await expect(page).toHaveURL(/\/es\/app$/);
  await expect(page.getByRole("heading", { name: "Tu nevera, en recetas" })).toBeVisible();
});

test("full flow: photo, ingredients, preferences, recipes, shopping list", async ({ page }) => {
  await page.goto("/es/app");
  await expect(page.getByRole("button", { name: /Estado:/ })).toContainText(/simulado|línea/i);

  await page.locator('input[type="file"][accept*="image/jpeg"]').setInputFiles(FIXTURE);
  await expect(page.getByRole("heading", { name: "¿Está todo bien?" })).toBeVisible({ timeout: 30_000 });

  const chips = page.getByRole("list", { name: "Ingredientes detectados" }).getByRole("listitem");
  await expect(chips.first()).toBeVisible();
  const before = await chips.count();

  const firstName = (await chips.first().innerText()).split("\n")[0].split("·")[0].trim();
  await page.getByRole("button", { name: `Quitar ${firstName}` }).click();
  await expect(chips).toHaveCount(before - 1);
  const input = page.getByRole("combobox", { name: "Agregar ingrediente" });
  await input.fill("ajo");
  await input.press("Enter");
  await expect(page.getByRole("button", { name: "Quitar ajo" })).toBeVisible();

  await page.getByRole("button", { name: "Preferencias", exact: true }).click();
  await page.getByRole("radio", { name: /Vegetariana/ }).click();
  await page.getByRole("button", { name: /Generar recetas/ }).click();

  const cards = page.locator("article");
  await expect(cards.first()).toBeVisible({ timeout: 30_000 });
  await expect(cards).toHaveCount(3);
  await expect(page.getByText(/Tienes \d+ de \d+ ingredientes/).first()).toBeVisible();
  await expect(page.getByText("La validación determinista revisó la respuesta del modelo")).toBeVisible();

  await cards.first().getByRole("button", { name: /Ver \d+ pasos/ }).click();
  await expect(cards.first().getByRole("listitem").filter({ hasText: /\w{8,}/ }).first()).toBeVisible();

  await page.getByRole("button", { name: /Lista de compras/ }).click();
  const sheet = page.getByRole("dialog", { name: "Lista de compras" });
  await expect(sheet).toBeVisible();
  const boxes = sheet.getByRole("checkbox");
  if ((await boxes.count()) > 0) {
    // The input is visually hidden; click its label.
    await sheet.locator("label").first().click();
    await expect(boxes.first()).toBeChecked();
  }
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
});

test("demo mode works without a model", async ({ page }) => {
  await page.goto("/es/app");
  await page.getByRole("button", { name: /Ver demo/ }).first().click();
  await expect(page.getByText(/Demo: un resultado real guardado/)).toBeVisible();
  await expect(page.locator("article")).toHaveCount(3);
});

test("evals and under-the-hood render", async ({ page }) => {
  await page.goto("/es/evals");
  await expect(page.getByRole("heading", { name: "Tabla comparativa" })).toBeVisible();
  await page.goto("/es/bajo-el-capo");
  await expect(page.getByRole("img", { name: /Arquitectura de Nevera AI/ }).first()).toBeAttached();
});

test("designed 404", async ({ page }) => {
  const res = await page.goto("/es/no-existe");
  expect(res?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: /no está en la nevera/ })).toBeVisible();
});

test.describe("i18n", () => {
  test("root redirects by Accept-Language", async ({ browser }) => {
    const en = await browser.newContext({ locale: "en-US" });
    const p1 = await en.newPage();
    await p1.goto("/");
    await expect(p1).toHaveURL(/\/en$/);
    await expect(p1.locator("html")).toHaveAttribute("lang", "en");
    await en.close();

    const es = await browser.newContext({ locale: "es-CL" });
    const p2 = await es.newPage();
    await p2.goto("/app");
    await expect(p2).toHaveURL(/\/es\/app$/);
    await es.close();
  });

  test("english landing, app and demo", async ({ page }) => {
    await page.goto("/en");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("already have");
    await page.getByRole("link", { name: /Try it now/ }).first().click();
    await expect(page).toHaveURL(/\/en\/app$/);
    await expect(page.getByRole("heading", { name: "Your fridge, as recipes" })).toBeVisible();
    await page.getByRole("button", { name: /View demo/ }).first().click();
    await expect(page.getByText(/Demo: a real saved result/)).toBeVisible();
    await expect(page.locator("article")).toHaveCount(3);
    await expect(page.getByText(/You have \d+ of \d+ ingredients/).first()).toBeVisible();
  });

  test("switcher keeps the path and remembers the choice", async ({ page }) => {
    await page.goto("/es/evals");
    await page.getByRole("link", { name: "English" }).click();
    await expect(page).toHaveURL(/\/en\/evals$/);
    await expect(page.getByRole("heading", { name: "Comparison table" })).toBeVisible();
    await page.goto("/");
    await expect(page).toHaveURL(/\/en$/);
  });

  test("english 404", async ({ page }) => {
    const res = await page.goto("/en/does-not-exist");
    expect(res?.status()).toBe(404);
    await expect(page.getByRole("heading", { name: /isn't in the fridge/ })).toBeVisible();
  });
});
