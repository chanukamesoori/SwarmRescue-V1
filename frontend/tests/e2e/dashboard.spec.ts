import { test, expect } from "@playwright/test";
import type { Snapshot } from "../../src/lib/types";

test("real backend negotiation, private map, failure recovery, controls and responsive UI", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const getState = async (): Promise<Snapshot> =>
    (await request.get("/api/simulation/snapshot")).json();
  await request.post("/api/simulation/reset", { data: {} });
  await page.goto("/");
  await expect(page.getByText("Engine connected")).toBeVisible();
  await expect(
    page.getByRole("img", { name: /Simulation map: observed/ }),
  ).toBeVisible();
  expect((await getState()).truth).toBeUndefined();
  expect((await getState()).survivors).toEqual([]);
  await page.getByLabel("Step one tick", { exact: true }).click();
  await expect.poll(async () => (await getState()).tick).toBe(1);
  const first = await getState();
  expect(
    first.messages.some((m) => m.performative === "ACCEPT_PROPOSAL"),
  ).toBeTruthy();
  await page.getByLabel("Filter message type").selectOption("ACCEPT_PROPOSAL");
  await expect(
    page
      .getByTestId("message-list")
      .getByText("ACCEPT_PROPOSAL", { exact: true })
      .first(),
  ).toBeVisible();
  const failed = first.drones.find((d) => d.assigned_sector)!;
  await page.getByLabel(`Select ${failed.id}`, { exact: true }).click();
  await expect(
    page.getByRole("img", { name: /Simulation map: private/ }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: `Disable ${failed.id}`, exact: true })
    .click();
  await expect
    .poll(
      async () =>
        (await getState()).drones.find((d) => d.id === failed.id)!.active,
    )
    .toBe(false);
  const stopped = (await getState()).drones.find(
    (d) => d.id === failed.id,
  )!.position;
  for (let i = 0; i < 50; i++) {
    if (
      (await getState()).metrics.recoveries.some(
        (r) => r.sector === failed.assigned_sector,
      )
    )
      break;
    await page.getByLabel("Step ten ticks").click();
    await expect(page.getByLabel("Step ten ticks")).toBeEnabled();
  }
  const recovered = await getState();
  expect(recovered.drones.find((d) => d.id === failed.id)!.position).toEqual(
    stopped,
  );
  expect(
    recovered.metrics.recoveries.some(
      (r) => r.sector === failed.assigned_sector && r.replacement !== failed.id,
    ),
  ).toBeTruthy();
  await expect(page.locator(".recovery-note")).toBeVisible();
  await page.getByRole("button", { name: "Ground truth (debug)" }).click();
  await expect(page.getByText(/DEBUG VIEW/)).toBeVisible();
  await page.getByRole("button", { name: "Observed", exact: true }).click();
  await page.getByLabel("Speed 4x").click();
  const tick = (await getState()).tick;
  await page.waitForTimeout(250);
  expect((await getState()).tick).toBe(tick);
  await page.getByRole("button", { name: "Resume", exact: true }).click();
  await expect.poll(async () => (await getState()).tick).toBeGreaterThan(tick);
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect.poll(async () => (await getState()).playing).toBe(false);
  await page.getByLabel("Filter message type").selectOption("");
  await page.screenshot({
    path: "test-results/dashboard-desktop.png",
    fullPage: true,
  });
  await page.getByLabel("Reset simulation").click();
  await expect.poll(async () => (await getState()).tick).toBe(0);
  expect((await getState()).drones.every((d) => d.active)).toBeTruthy();
  await page.getByLabel("Random seed").fill("123");
  await page.getByRole("button", { name: "Generate scenario" }).click();
  await expect.poll(async () => (await getState()).config.seed).toBe(123);
  const downloadPromise = page.waitForEvent("download");
  await page.getByLabel("Export run JSON").click();
  expect((await downloadPromise).suggestedFilename()).toContain("swarmrescue");
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("img", { name: /Simulation map: observed/ }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/dashboard-mobile.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("environment controls execute scheduled events against the backend", async ({
  page,
  request,
}) => {
  await request.post("/api/simulation/reset", { data: {} });
  await page.goto("/");
  await expect(page.getByText("Engine connected")).toBeVisible();
  await page.getByText(/Environmental events ·/).click();
  await page
    .getByLabel("Environmental event", { exact: true })
    .selectOption("DISCONNECT");
  await page
    .getByRole("button", { name: "Schedule event", exact: true })
    .click();
  await expect(
    page.getByText(/Environmental events · 1 scheduled/),
  ).toBeVisible();
  await page.getByLabel("Step one tick", { exact: true }).click();
  await expect(
    page.getByText("Offline drones: D01", { exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Environmental event", { exact: true })
    .selectOption("RESTORE");
  await page
    .getByRole("button", { name: "Schedule event", exact: true })
    .click();
  await expect(
    page.getByText(/Environmental events · 1 scheduled/),
  ).toBeVisible();
  await page.getByLabel("Step one tick", { exact: true }).click();
  await expect(
    page.getByText("Offline drones: None", { exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Environmental event", { exact: true })
    .selectOption("FLOOD");
  await page.getByLabel("Event X", { exact: true }).fill("15");
  await page.getByLabel("Event Y", { exact: true }).fill("27");
  await page
    .getByRole("button", { name: "Schedule event", exact: true })
    .click();
  await expect(
    page.getByText(/Environmental events · 1 scheduled/),
  ).toBeVisible();
  await page.getByLabel("Step one tick", { exact: true }).click();
  await expect
    .poll(async () => {
      const state = await (
        await request.get("/api/simulation/snapshot?debug=true")
      ).json();
      return state.truth.flooded.length;
    })
    .toBeGreaterThan(0);
});

test("V2 strategy, BDI inspector, measured comparisons, local jobs and CSV export", async ({
  page,
  request,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await request.post("/api/simulation/reset", { data: {} });
  await page.goto("/");
  await expect(page.getByText("Engine connected")).toBeVisible();
  await page
    .getByLabel("Cooperation strategy", { exact: true })
    .selectOption("adaptive");
  await page.getByRole("button", { name: "Generate scenario" }).click();
  await expect(page.locator(".active-strategy")).toHaveText(
    "Adaptive cooperative MAS",
  );
  await page.getByLabel("Step one tick", { exact: true }).click();
  const liveState = await (
    await request.get("/api/simulation/snapshot")
  ).json();
  const assigned = liveState.drones.find(
    (d: { assigned_sector: string | null }) => d.assigned_sector,
  );
  await page.getByLabel(`Select ${assigned.id}`, { exact: true }).click();
  await expect(
    page.getByRole("region", { name: "BDI reasoning" }),
  ).toBeVisible();
  await expect(page.locator(".reason-block")).toContainText(
    "Adaptive adjustment",
  );
  await expect(
    page.getByRole("heading", { name: "Desires", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Committed intention", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/v2-simulation-desktop.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Experiments", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Compare coordination strategies" }),
  ).toBeVisible();
  await expect(
    page.getByText("Measured strategy comparison", { exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Comparison metric")
    .selectOption("communication_bytes");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export comparison CSV" }).click();
  expect((await download).suggestedFilename()).toContain(".csv");
  await page.getByLabel("Comparison results").selectOption("failure-and-flood");
  await expect(page.locator(".result-context")).toContainText("1 failures");
  await page.screenshot({
    path: "test-results/v2-research-desktop.png",
    fullPage: true,
  });
  await page.getByLabel("Experiment seeds", { exact: true }).fill("42");
  await page.getByLabel("Experiment step limit", { exact: true }).fill("2");
  await page
    .getByRole("button", { name: "Run all four strategies", exact: true })
    .click();
  await expect(
    page.getByText("Comparison complete", { exact: true }),
  ).toBeVisible({ timeout: 45000 });
  await expect(page.locator(".result-context")).toContainText("2 step limit");
  await expect(page.locator(".comparison-cards")).toContainText("0% complete");
  const secondDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export comparison CSV" }).click();
  expect((await secondDownload).suggestedFilename()).toContain(".csv");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "test-results/v2-research-mobile.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Simulation", exact: true }).click();
  await expect(page.getByRole("img", { name: /Simulation map/ })).toBeVisible();
  expect(errors).toEqual([]);
});
