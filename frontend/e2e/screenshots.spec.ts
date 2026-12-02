import { test, type Page } from "@playwright/test";
import path from "node:path";

/** README screenshots: SCREENSHOTS=1 npx playwright test e2e/screenshots.spec.ts */
test.skip(!process.env.SCREENSHOTS, "solo bajo demanda");

const OUT = path.join(__dirname, "..", "..", "docs", "screenshots");
const FIXTURE = path.join(__dirname, "fixture-nevera.jpg");

async function clean(page: Page) {
  await page.addStyleTag({ content: "[data-sonner-toaster]{display:none!important}" });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(300);
}

async function setTheme(page: Page, theme: "light" | "dark") {
  await page.addInitScript((t) => localStorage.setItem("theme", t), theme);
}

test("landing desktop light", async ({ page }) => {
  await setTheme(page, "light");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/es");
  await page.waitForTimeout(5200);
  await clean(page);
  await page.screenshot({ path: `${OUT}/landing-desktop.png` });
});

test("recipes desktop dark", async ({ page }) => {
  await setTheme(page, "dark");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/es/app");
  await page.locator('input[type="file"][accept*="image/jpeg"]').setInputFiles(FIXTURE);
  await page.getByRole("button", { name: "Preferencias", exact: true }).click({ timeout: 30_000 });
  await page.getByRole("button", { name: /Generar recetas/ }).click();
  await page.locator("article").first().waitFor({ timeout: 30_000 });
  await page.locator("article").first().getByRole("button", { name: /Ver \d+ pasos/ }).click();
  await page.waitForTimeout(1500);
  await clean(page);
  await page.screenshot({ path: `${OUT}/recipes-desktop-dark.png`, fullPage: true });
});

test("ingredients mobile", async ({ page }) => {
  await setTheme(page, "light");
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/es/app");
  await page.locator('input[type="file"][accept*="image/jpeg"]').setInputFiles(FIXTURE);
  await page.getByRole("heading", { name: "¿Está todo bien?" }).waitFor({ timeout: 30_000 });
  await page.waitForTimeout(900);
  await clean(page);
  await page.screenshot({ path: `${OUT}/ingredients-mobile.png`, fullPage: true });
});

test("evals desktop", async ({ page }) => {
  await setTheme(page, "light");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/es/evals");
  await page.getByRole("heading", { name: "Tabla comparativa" }).waitFor();
  await page.waitForTimeout(600);
  await clean(page);
  await page.screenshot({ path: `${OUT}/evals-desktop.png`, fullPage: true });
});
