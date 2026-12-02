import { readFileSync } from "node:fs";
import { expect, readFixture, test, waitForApi } from "./fixtures";
import { type User } from "./types";

const users = readFixture<User[]>("users");
// administers no shared project, so may delete their account
const member = users.find((user) => user.email === "john.doe@example.com")!;
// administers "BTest 3" and "Test 4"
const admin = users.find((user) => user.email === "david.doe@example.com")!;

test.describe("your data in settings", () => {
  test("leaves the user out of statistics, after a reload too", async ({
    page,
    loginAs,
  }) => {
    await loginAs(member, "settings");
    const exclusionSwitch = page.locator("[data-cy-exclude-from-statistics]");
    await expect(exclusionSwitch).toHaveAttribute("data-state", "unchecked");

    await Promise.all([waitForApi(page, "PATCH", "/me/profile"), exclusionSwitch.click()]);
    await page.reload();

    await expect(exclusionSwitch).toHaveAttribute("data-state", "checked");
  });

  test("downloads everything held about the user as JSON", async ({ page, loginAs }) => {
    await loginAs(member, "settings");

    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.locator("[data-cy-download-my-data]").click(),
    ]);

    expect(download.suggestedFilename()).toBe("my-data.json");
    const data = JSON.parse(readFileSync(await download.path(), "utf8"));
    expect(data.profile.email).toBe(member.email);
  });

  test("deletes the account once the user types their email", async ({
    page,
    loginAs,
  }) => {
    await loginAs(member, "settings");
    await page.locator("[data-cy-delete-account]").click();
    const confirm = page.locator("[data-cy-confirm-delete-account]");
    await expect(confirm).toBeDisabled();

    await page.locator("[data-cy-confirm-email]").fill(member.email);
    await Promise.all([waitForApi(page, "DELETE", "/me/"), confirm.click()]);

    await expect(page).toHaveURL(/\/login/);
  });

  test("tells an admin of shared projects to transfer them first", async ({
    page,
    loginAs,
  }) => {
    await loginAs(admin, "settings");
    await page.locator("[data-cy-delete-account]").click();
    await page.locator("[data-cy-confirm-email]").fill(admin.email);

    await page.locator("[data-cy-confirm-delete-account]").click();

    await expect(page.getByRole("alert")).toContainText("Test 4");
    await expect(page).toHaveURL(/\/settings/);
  });
});
