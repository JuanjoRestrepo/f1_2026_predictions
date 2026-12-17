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
    await expect(
      page.getByRole("heading", { name: "World Championship Circuit Intelligence" }),
    ).toBeVisible();
    // Verify Natural Earth vector map renders country paths + regional camera zoom works.
    const mapSvg = page.getByRole("img", {
      name: "Interactive 2026 Formula 1 World Calendar Circuit DNA Map",
    });
    await expect(mapSvg).toBeVisible();
    await expect(mapSvg.locator("[data-circuit-pin='true']")).toHaveCount(23);
    await page.getByRole("button", { name: "Europe", exact: true }).click();
    await expect(page.getByText("5.2×")).toBeVisible();
    await page.getByRole("button", { name: "Reset map view" }).click();
    await expect(page.getByText("1.0×")).toBeVisible();
    await expect(page.getByText("Calibration by Race Regime (95% Bootstrap CI)")).toBeVisible();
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
    await expect(page.getByText("Stochastic Strategy Distribution")).toBeVisible();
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
      page.getByRole("heading", { name: /F1 Historical Intelligence Hub/i }),
    ).toBeVisible();
    // Guard against internal infrastructure disclosure in public-facing UI.
    const historyBody = await page.locator("body").innerText();
    for (const forbidden of [
      "main.f1_history",
      "Unity Catalog",
      "Databricks Lakehouse",
      "Gold Marts",
      "Star Schema",
    ]) {
      expect(historyBody).not.toContain(forbidden);
    }
    await expect(page.locator("#back-to-main-page-button")).toBeVisible();
    await page.locator("#back-to-main-page-button").click();
    await expect(page.getByText("2026 Season Calendar")).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("mobile navbar keeps brand title separated from History link without overlap", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    const brandBox = await page.locator("#nav-brand-title").boundingBox();
    const historyBox = await page
      .locator("#nav-history-hub-link")
      .boundingBox();
    expect(brandBox).not.toBeNull();
    expect(historyBox).not.toBeNull();
    if (brandBox && historyBox) {
      expect(brandBox.x + brandBox.width).toBeLessThan(historyBox.x);
    }
    const homeBody = await page.locator("body").innerText();
    expect(homeBody).not.toContain("Unity Catalog");
    expect(homeBody).not.toContain("Star Schema");
  });
});
