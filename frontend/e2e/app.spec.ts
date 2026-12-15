import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

const USER = process.env.E2E_USER ?? "admin";
const PASSWORD = process.env.E2E_PASSWORD ?? "";
const SHOTS = resolve(process.env.E2E_SHOTS ?? "e2e/screenshots");
const SIZES = { phone: { width: 375, height: 800 }, tablet: { width: 768, height: 900 }, desktop: { width: 1280, height: 900 } };

test.beforeAll(() => mkdirSync(SHOTS, { recursive: true }));

async function noAccessibilityViolations(page: Page, what: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const summary = violations.map((v) => `${v.impact} ${v.id}: ${v.help} (${v.nodes.length}) ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`);
  expect(summary, `accessibility problems on ${what}`).toEqual([]);
}

async function signIn(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Username").fill(USER);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: /^Sign in/ }).click();
  await expect(page).toHaveURL(/\/app/);
}

test.describe("public pages", () => {
  test("landing page has the story, working links and no accessibility problems", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("One patient, many records");
    for (const name of ["The problem", "How it works", "What is in the box", "Evidence", "Safety and privacy"]) {
      await expect(page.getByText(name, { exact: false }).first()).toBeVisible();
    }
    await noAccessibilityViolations(page, "the landing page");
    await page.getByRole("link", { name: "Sign in" }).first().click();
    await expect(page).toHaveURL(/\/login$/);
  });

  for (const [name, size] of Object.entries(SIZES)) {
    test(`landing and login look right on a ${name}`, async ({ page }) => {
      await page.setViewportSize(size);
      await page.goto("/");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      // nothing may force sideways scrolling
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, "horizontal overflow on the landing page").toBeLessThanOrEqual(0);
      await page.screenshot({ path: `${SHOTS}/landing-${name}.png`, fullPage: true });
      await page.goto("/login");
      await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
      await page.screenshot({ path: `${SHOTS}/login-${name}.png`, fullPage: true });
      await noAccessibilityViolations(page, `the sign-in page (${name})`);
    });
  }

  test("an unknown address shows a helpful page, not a blank one", async ({ page }) => {
    await page.goto("/nothing/here");
    await expect(page.getByRole("heading", { name: /page does not exist/i })).toBeVisible();
  });
});

test.describe("sign-in", () => {
  test("the app asks for sign-in, remembers where you were going and refuses a wrong password", async ({ page }) => {
    await page.goto("/app/review");
    await expect(page).toHaveURL(/\/login$/);
    await page.getByLabel("Username").fill(USER);
    await page.getByLabel("Password", { exact: true }).fill("not-the-password");
    await page.getByRole("button", { name: /^Sign in/ }).click();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: /^Sign in/ }).click();
    await expect(page).toHaveURL(/\/app\/review$/);
    await expect(page.getByRole("heading", { name: "Review queue" })).toBeVisible();
  });

  test("signing out returns to the sign-in page and closes the app", async ({ page }) => {
    await signIn(page);
    await page.getByRole("button", { name: /sign out/i }).first().click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto("/app");
    await expect(page).toHaveURL(/\/login$/);
  });
});

test.describe("the app, signed in", () => {
  test.skip(!PASSWORD, "set E2E_PASSWORD to run these");
  test.beforeEach(async ({ page }) => signIn(page));

  test("find a patient with a misspelt record", async ({ page }) => {
    await expect(page.getByRole("heading", { name: "Find a patient" })).toBeVisible();
    await page.getByRole("button", { name: "Typo and nickname" }).click();
    await expect(page.getByText(/candidates scored/)).toBeVisible();
    await noAccessibilityViolations(page, "the match page with results");
  });

  test("every screen opens, loads data and passes the accessibility scan", async ({ page }) => {
    for (const [path, heading] of [
      ["/app", "Find a patient"],
      ["/app/review", "Review queue"],
      ["/app/entities", "Entity explorer"],
      ["/app/assistant", "Assistant"],
      ["/app/metrics", "Metrics"],
    ] as const) {
      await page.goto(path); // a full page load: the deep link must work and the session must survive it
      await expect(page.getByRole("heading", { name: heading, level: 1 })).toBeVisible();
      await expect(page.getByRole("alert")).toHaveCount(0);
      await page.waitForLoadState("networkidle");
      await noAccessibilityViolations(page, path);
      await page.screenshot({ path: `${SHOTS}/app-${path.replace(/^\/app\/?/, "") || "match"}-desktop.png`, fullPage: true });
    }
  });

  test("review: a pair shows both records and the reasons, and a decision is saved", async ({ page }) => {
    await page.goto("/app/review");
    await expect(page.getByRole("heading", { name: "Review queue", level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    test.skip((await page.getByText("Nothing left to review").count()) > 0, "the review queue is empty in this database");
    await expect(page.getByRole("button", { name: /Same person/ }).first()).toBeVisible();
    await expect(page.getByText("Why the model is unsure").first()).toBeVisible();
    await noAccessibilityViolations(page, "the review queue with pairs");
    await page.screenshot({ path: `${SHOTS}/app-review-pairs-desktop.png`, fullPage: false });
    const before = await page.getByText(/undecided pairs?/).first().textContent();
    await page.getByRole("button", { name: /Unsure/ }).first().click();
    await expect(page.getByText("Decision saved")).toBeVisible();
    await expect(page.getByText(/undecided pairs?/).first()).not.toHaveText(before ?? "");
  });

  test("an entity opens from its address and shows its records", async ({ page }) => {
    await page.goto("/app/review");
    await page.waitForLoadState("networkidle");
    test.skip((await page.getByRole("link", { name: /^entity \d+$/ }).count()) === 0, "no entity link on the review page");
    await page.getByRole("link", { name: /^entity \d+$/ }).first().click();
    await expect(page).toHaveURL(/\/app\/entities\/\d+$/);
    await expect(page.getByRole("heading", { name: /^Entity \d+$/ })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await noAccessibilityViolations(page, "the entity page");
    await page.screenshot({ path: `${SHOTS}/app-entity-desktop.png`, fullPage: true });
  });

  test("metrics tabs switch and show charts", async ({ page }) => {
    await page.goto("/app/metrics");
    for (const tab of ["Accuracy", "Robustness", "AI copilot", "Overview"]) {
      await page.getByRole("tab", { name: tab }).click();
      await expect(page.getByRole("tab", { name: tab, selected: true })).toBeVisible();
      await page.waitForLoadState("networkidle");
      await noAccessibilityViolations(page, `metrics: ${tab}`);
    }
  });

  test("the app works on a phone: the menu opens and nothing overflows", async ({ page }) => {
    await page.setViewportSize(SIZES.phone);
    await page.goto("/app");
    await page.getByRole("button", { name: /menu/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/app-menu-phone.png` });
    await page.keyboard.press("Escape");
    for (const path of ["/app", "/app/review", "/app/metrics"]) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `horizontal overflow on ${path}`).toBeLessThanOrEqual(0);
      await page.screenshot({ path: `${SHOTS}/app-${path.replace(/^\/app\/?/, "") || "match"}-phone.png`, fullPage: true });
    }
  });
});
