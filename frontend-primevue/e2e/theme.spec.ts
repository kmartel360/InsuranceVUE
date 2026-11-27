import { expect, test } from "@playwright/test";

test("login screen renders primary #1B2430 theme tokens", async ({ page }) => {
  await page.goto("/login");

  const signInButton = page.getByRole("button", { name: "Sign in", exact: true });
  await expect(signInButton).toBeVisible();

  const colors = await page.evaluate(() => {
    const rootStyle = getComputedStyle(document.documentElement);
    const submitBtn = document.querySelector<HTMLButtonElement>('button[type="submit"]');
    return {
      navy900: rootStyle.getPropertyValue("--color-navy-900").trim().toLowerCase(),
      primaryColor: rootStyle.getPropertyValue("--p-primary-color").trim().toLowerCase(),
      submitBg: submitBtn ? getComputedStyle(submitBtn).backgroundColor : null,
    };
  });

  expect(colors.navy900).toBe("#1b2430");
  expect(colors.submitBg).toBe("rgb(27, 36, 48)");
});
