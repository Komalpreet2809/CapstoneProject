import { expect, test } from "@playwright/test";
import { closeDrivePopup } from "./personas";

// The hosteller persona has one course below 75% and a hostel fee due soon (seed data).
test("nudges: the badge counts reminders and a tap asks the matching question", async ({ page }) => {
  await page.goto("/");
  await closeDrivePopup(page);
  const fab = page.getByRole("button", { name: /Open VoiceServe voice assistant, \d+ new reminders?/ });
  await expect(fab).toBeVisible();

  await fab.click();
  const panel = page.getByRole("dialog", { name: "VoiceServe assistant" });
  const reminders = panel.getByRole("region", { name: "Reminders" });
  // Most urgent first: the low-attendance course; the fee due soon is in the list too.
  await expect(reminders.getByRole("button").first()).toContainText(/attendance in .+ is \d+ percent, below 75/);
  await expect(reminders.getByRole("button", { name: /rupees is due/ })).toBeVisible();

  // Seen once, the badge goes away (for this browser session).
  await expect(page.getByRole("button", { name: "Open VoiceServe voice assistant", exact: true })).toBeVisible();

  await reminders.getByRole("button").first().click();
  await expect(panel.locator(".bubble.agent").last()).toContainText(/you've attended \d+ of \d+ classes/);
});
