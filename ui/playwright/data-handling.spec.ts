import { expect, test } from "./fixtures";

test.describe("how your data is handled", () => {
  test("is readable before signing in, and linked from the login page", async ({
    page,
  }) => {
    await page.goto("login");
    await page.getByRole("link", { name: "How your data is handled" }).click();

    await expect(page).toHaveURL(/\/data-handling/);
    await expect(page.getByTestId("data-retention")).toBeVisible();
    await expect(page.getByTestId("data-export")).toContainText(
      "Nothing is sent to a data warehouse.",
    );
  });
});
