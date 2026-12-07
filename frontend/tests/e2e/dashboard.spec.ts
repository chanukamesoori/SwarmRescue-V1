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
