import { expect, Page, test } from "@playwright/test";

const password = process.env.DEMO_PASSWORD ?? "Synapse-demo-1";

async function signIn(page: Page, who: string) {
  await page.goto("/");
  await page.getByLabel("Email").fill(`${who}@synapse.dev`);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Command Center" })).toBeVisible();
}

test("analyst investigates and escalates, reviewer approves", async ({ browser }) => {
  const analyst = await (await browser.newContext()).newPage();
  await signIn(analyst, "analyst");
  await analyst.getByRole("link", { name: "My Workspace" }).click();
  await analyst.getByLabel("Statuses").selectOption("ASSIGNED");
  await analyst
    .getByRole("link", { name: /^#\d+$/ })
    .first()
    .click();
  const url = analyst.url();
  await analyst.getByRole("button", { name: "Run AI investigation" }).click();
  await expect(analyst.getByText("Agent execution trace")).toBeVisible({ timeout: 30_000 });
  await analyst.getByRole("button", { name: "Escalate" }).click();
  await analyst.getByRole("button", { name: "Confirm" }).click();
  await expect(analyst.getByText("ESCALATED", { exact: true }).first()).toBeVisible();

  const reviewer = await (await browser.newContext()).newPage();
  await signIn(reviewer, "reviewer");
  await reviewer.goto(url.replace(/^https?:\/\/[^/]+/, ""));
  // The token lives in sessionStorage, so a full navigation in the same tab stays signed in.
  await reviewer.getByLabel("Review comment").fill("Evidence reviewed, agreed.");
  await reviewer.getByRole("button", { name: "Approve" }).click();
  await reviewer.getByRole("button", { name: "Confirm" }).click();
  await expect(reviewer.getByText("APPROVED", { exact: true }).first()).toBeVisible();
});

test("every page renders without errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await signIn(page, "admin");
  for (const name of ["Transactions", "Case Queue", "Investigation Lab", "RL Lab", "Evaluation", "Governance"]) {
    await page.getByRole("link", { name, exact: true }).click();
    await expect(page.locator("h1")).toBeVisible();
    await page.waitForLoadState("networkidle");
    await page.screenshot({ path: `test-results/shots/${name.replaceAll(" ", "-")}.png` });
  }
  await page.getByRole("link", { name: "Investigation Lab" }).click();
  await page.getByRole("button", { name: "What does policy say about escalation?" }).click();
  await expect(page.getByText("MOCK MODE").first()).toBeVisible();
  expect(errors).toEqual([]);
});
