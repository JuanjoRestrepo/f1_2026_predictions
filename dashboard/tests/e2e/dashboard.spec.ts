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
    const csp = response?.headers()["content-security-policy"] ?? "";
    expect(csp).toContain("object-src 'none'");
    expect(csp).toContain("base-uri 'self'");
    expect(csp).toContain("media-src 'self' https://livetiming.formula1.com");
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
    // Switch all toggles (including AI Race Analysis) to Predicted and verify
    // genuine Gemini analysis is rendered instead of fallback placeholder text.
    const predictedButtons = page.getByRole("button", { name: /^Predicted$/i });
    const toggleCount = await predictedButtons.count();
    for (let i = 0; i < toggleCount; i += 1) {
      await predictedButtons.nth(i).click();
    }
    await expect(page.getByText("Narrative Synthesis Underway")).toHaveCount(0);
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
    await expect(page.getByText("Overtakes & Racecraft").first()).toBeVisible();
    await expect(page.getByText("Pit-Wall Team Radio").first()).toBeVisible();
    await page.locator("#back-to-main-page-button").click();
    await expect(page.getByText("2026 Season Calendar")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("history hub renders 1950-2026 analytics page and navigates home cleanly", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto("/history");
    await expect(
      page.getByRole("heading", { name: /Formula 1 Historical Intelligence/i }),
    ).toBeVisible();
    await expect(page.locator("#back-to-main-page-button")).toBeVisible();
    await page.locator("#back-to-main-page-button").click();
    await expect(page.getByText("2026 Season Calendar")).toBeVisible();
    expect(errors).toEqual([]);
  });
});
