import { expect, test } from "@playwright/test";
import { closeDrivePopup } from "./personas";

// The staff dashboard runs on its own port; demo staff accounts come from compose.yaml.
const DESK = process.env.E2E_DASHBOARD_URL ?? "http://localhost:3001";
const STAFF_PASSWORD = process.env.E2E_STAFF_PASSWORD ?? "Staff@1234";

test("hand-off: asking for a person puts a live card on the staff desk", async ({ page, browser }) => {
  // Staff signs in first, so the card has to arrive over the live stream.
  const staff = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const desk = await staff.newPage();
  await desk.goto(`${DESK}/login`);
  await desk.getByLabel("Username").fill("admin");
  await desk.getByLabel("Password").fill(STAFF_PASSWORD);
  await desk.getByRole("button", { name: "Sign in" }).click();
  await expect(desk.getByText("● Live")).toBeVisible();
  const before = await desk.getByTestId("handoff-card").count();

  // The student asks the assistant for a person.
  await page.goto("/");
  await closeDrivePopup(page);
  await page.getByRole("button", { name: "Open VoiceServe voice assistant" }).click();
  const panel = page.getByRole("dialog", { name: "VoiceServe assistant" });
  await panel.getByRole("textbox", { name: "Type a question" }).fill("I want to talk to a real person");
  await panel.getByRole("button", { name: "Send" }).click();
  await expect(panel.locator(".bubble.agent").last()).toContainText(/staff|person|team/i);

  // The card appears without a reload, with the reason and an Acknowledge button.
  await expect(desk.getByTestId("handoff-card")).toHaveCount(before + 1);
  const card = desk.getByTestId("handoff-card").filter({ hasText: "Asked for a person" }).first();
  await expect(card).toContainText("24100001");
  await card.getByRole("button", { name: "Acknowledge" }).click();
  await expect(card).toContainText("Acknowledged by admin");

  // A viewer account sees the same card with the student ID masked.
  const viewerCtx = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const viewer = await viewerCtx.newPage();
  await viewer.goto(`${DESK}/login`);
  await viewer.getByLabel("Username").fill("viewer");
  await viewer.getByLabel("Password").fill(STAFF_PASSWORD);
  await viewer.getByRole("button", { name: "Sign in" }).click();
  const seen = viewer.getByTestId("handoff-card").first();
  await expect(seen).toContainText("****01");
  await expect(seen).not.toContainText("24100001");
  await expect(seen.getByRole("button", { name: "Acknowledge" })).toHaveCount(0);

  await staff.close();
  await viewerCtx.close();
});
