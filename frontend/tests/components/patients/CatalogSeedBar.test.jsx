/**
 * TEST SUITE (CATALOG SEED BAR)
 * Description: Unit tests for `CatalogSeedBar` rendering, progress calculation, trigger button state, and error feedback.
 * Responsibility: Verifies initial/idle rendering, running progress bar and counts, completed summary, failed/error alerts, and button disabled behavior.
 * Independence: Uses Vitest and React Testing Library without live network or external state.
 */

//#region Import

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

// Component Under Test
import { CatalogSeedBar } from "../../../src/components/patients/CatalogSeedBar.jsx";

//#endregion

//#region Lifecycle

afterEach(() => {
  cleanup();
});

//#endregion

//#region Tests

describe("CatalogSeedBar", () => {
  // Checks idle state rendering and clicking the seed button invokes onStartSeed.
  it("renders idle state and triggers onStartSeed when clicked", () => {
    const onStartSeed = vi.fn();

    render(
      <CatalogSeedBar
        recordsCount={0}
        onStartSeed={onStartSeed}
      />
    );

    expect(screen.getByText("Dataset Catalog")).toBeTruthy();
    expect(screen.getByText("idle")).toBeTruthy();
    expect(screen.getByText("0 records available")).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();

    const button = screen.getByRole("button", { name: "Seed catalog" });
    expect(button.disabled).toBe(false);

    fireEvent.click(button);
    expect(onStartSeed).toHaveBeenCalledTimes(1);
  });

  // Checks running progress bar percentage, counts, source, and disabled button.
  it("renders progress bar, counts, and disables button while running", () => {
    render(
      <CatalogSeedBar
        progress={{
          status: "running",
          current_source: "mitdb",
          processed: 25,
          total: 100,
          seeded_count: 24,
          skipped_count: 1,
          error: null,
        }}
        recordsCount={24}
        onStartSeed={vi.fn()}
      />
    );

    const button = screen.getByRole("button", { name: "Seeding..." });
    expect(button.disabled).toBe(true);

    const progressBar = screen.getByRole("progressbar");
    expect(progressBar.getAttribute("aria-valuenow")).toBe("25");
    expect(screen.getByText(/25\/100 \(25%\) · mitdb/)).toBeTruthy();
  });

  // Checks completed summary and label change to Re-seed catalog.
  it("renders completed counts and allows re-seeding", () => {
    render(
      <CatalogSeedBar
        progress={{
          status: "completed",
          current_source: null,
          processed: 101,
          total: 101,
          seeded_count: 99,
          skipped_count: 2,
          error: null,
        }}
        recordsCount={99}
        onStartSeed={vi.fn()}
      />
    );

    const progressBar = screen.getByRole("progressbar");
    expect(progressBar.getAttribute("aria-valuenow")).toBe("100");
    expect(screen.getByText(/99 records available/)).toBeTruthy();
    expect(screen.getByText(/\+99 seeded, 2 skipped/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Re-seed catalog" }).disabled).toBe(false);
  });

  // Checks safe 0% clamping when total is zero or negative.
  it("clamps progress percentage to 0 when total is zero", () => {
    render(
      <CatalogSeedBar
        isStarting={true}
        progress={{
          status: "running",
          current_source: null,
          processed: 5,
          total: 0,
          seeded_count: 0,
          skipped_count: 0,
          error: null,
        }}
        onStartSeed={vi.fn()}
      />
    );

    expect(screen.getByRole("progressbar").getAttribute("aria-valuenow")).toBe("0");
    expect(screen.getByRole("button", { name: "Starting..." }).disabled).toBe(true);
  });

  // Checks error alert rendering from prop or failed job payload.
  it("renders alert message when an error occurs", () => {
    const { rerender } = render(
      <CatalogSeedBar
        error="Unable to reach the server"
        onStartSeed={vi.fn()}
      />
    );

    expect(screen.getByRole("alert").textContent).toBe("Unable to reach the server");

    rerender(
      <CatalogSeedBar
        progress={{
          status: "failed",
          current_source: null,
          processed: 10,
          total: 99,
          seeded_count: 10,
          skipped_count: 0,
          error: "Dataset directory missing",
        }}
        onStartSeed={vi.fn()}
      />
    );

    expect(screen.getByRole("alert").textContent).toBe("Dataset directory missing");
  });
});

//#endregion