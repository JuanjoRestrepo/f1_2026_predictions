import { test, expect } from "@playwright/test";

test.describe("F1 2026 Dashboard E2E", () => {
  test("home page renders completed 2026 season, standings, and calendar without console errors", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    page.on("pageerror", (err) => errors.push(err.message));

    const response = await page.goto("/");
    expect(response?.headers()["x-frame-options"]).toBe("DENY");
    expect(response?.headers()["x-content-type-options"]).toBe("nosniff");
    await expect(page.getByText("2026 Season Calendar")).toBeVisible();
    await expect(page.getByText("2026 Championship Standings")).toBeVisible();
    await expect(page.getByText("23 / 23")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("round 22 renders actual & predicted toggles without console errors", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });

    await page.goto("/race/22");
    await expect(
      page.getByRole("heading", { name: "Qatar Grand Prix", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Finishing Order").first()).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("round 23 season finale renders actual & predicted data and navigates home cleanly", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });

    await page.goto("/race/22");
    await page.goto("/race/23");
    await expect(
      page.getByRole("heading", { name: "Abu Dhabi Grand Prix", exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Finishing Order").first()).toBeVisible();
    await page.locator("#back-to-main-page-button").click();
    await expect(page.getByText("2026 Season Calendar")).toBeVisible();
    expect(errors).toEqual([]);
  });
});
