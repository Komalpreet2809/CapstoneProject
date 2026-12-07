import { expect, test } from "@playwright/test";
import { closeDrivePopup } from "./personas";

// The hosteller persona has one course below 75% and fees due (seed data).
test("nudges: the badge counts reminders and a tap asks the matching question", async ({ page }) => {
  await page.goto("/");
  await closeDrivePopup(page);
  const fab = page.getByRole("button", { name: /Open VoiceServe voice assistant, \d+ new reminders?/ });
  await expect(fab).toBeVisible();

  await fab.click();
  const panel = page.getByRole("dialog", { name: "VoiceServe assistant" });
  const reminders = panel.getByRole("region", { name: "Reminders" });
  // Urgent ones (class "high": overdue fees, low attendance) come before the rest.
  const attendance = reminders.getByRole("button", { name: /attendance in .+ is \d+ percent, below 75/ });
  await expect(attendance).toHaveClass(/high/);
  await expect(reminders.getByRole("button", { name: /rupees/ }).first()).toBeVisible();
  const classes = await reminders.getByRole("button").evaluateAll((els) => els.map((e) => e.className));
  const urgent = classes.map((c) => c.includes("high"));
  expect(urgent).toEqual([...urgent].sort((a, b) => Number(b) - Number(a)));

  // Seen once, the badge goes away (for this browser session).
  await expect(page.getByRole("button", { name: "Open VoiceServe voice assistant", exact: true })).toBeVisible();

  await attendance.click();
  await expect(panel.locator(".bubble.agent").last()).toContainText(/you've attended \d+ of \d+ classes/);
});
