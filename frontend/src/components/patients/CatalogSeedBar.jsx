/**
 * COMPONENT (CATALOG SEED BAR)
 * Description: Compact horizontal bar for triggering background dataset catalog seeding and displaying progress.
 * Responsibility: Renders seed status, record count summary, progress bar, error feedback, and trigger button.
 * Independence: Pure presentational component driven by props from parent or custom hook.
 */

//#region Helpers

/**
 * Compute a safe percentage between 0 and 100 from processed and total counts.
 *
 * @param {number} processed - Number of processed items.
 * @param {number} total - Total number of items to process.
 * @returns {number} Rounded percentage clamped to [0, 100].
 */
function computePercent(processed, total) {
  if (!Number.isFinite(processed) || !Number.isFinite(total) || total <= 0) {
    return 0;
  }
  return Math.min(100, Math.max(0, Math.round((processed / total) * 100)));
}

//#endregion

//#region Component

/**
 * Render a horizontal catalog seeding bar with trigger button and progress indicator.
 *
 * @param {object} props - Component properties.
 * @param {object} [props.progress] - Current SeedProgressResponse state.
 * @param {boolean} [props.isStarting=false] - True while the initial POST request is in flight.
 * @param {string | null} [props.error=null] - Error message from starting, polling, or seeding.
 * @param {number} [props.recordsCount=0] - Number of catalog records currently loaded.
 * @param {boolean} [props.isLoadingRecords=false] - True while refreshing catalog records.
 * @param {() => void | Promise<void>} props.onStartSeed - Callback invoked when the seed button is clicked.
 * @returns {React.JSX.Element} Rendered catalog seed bar.
 */
export function CatalogSeedBar({
  progress = null,
  isStarting = false,
  error = null,
  recordsCount = 0,
  isLoadingRecords = false,
  onStartSeed,
}) {
  const status = progress?.status ?? "idle";
  const processed = progress?.processed ?? 0;
  const total = progress?.total ?? 0;
  const seededCount = progress?.seeded_count ?? 0;
  const skippedCount = progress?.skipped_count ?? 0;
  const currentSource = progress?.current_source ?? null;
  const jobError = progress?.error ?? null;

  const isRunning = status === "running" || isStarting;
  const showProgress =
    status === "running" || status === "completed" || status === "failed" || isStarting;
  const percent = computePercent(processed, total);
  const displayError = error || (status === "failed" ? jobError || "Catalog seeding failed" : null);

  return (
    <section
      className="catalog-seed-bar"
      aria-label="Dataset catalog seeding"
      data-seed-status={status}
    >
      <div className="catalog-seed-bar__main">
        <div className="catalog-seed-bar__meta">
          <span className="catalog-seed-bar__title">Dataset Catalog</span>
          <span className="catalog-seed-bar__badge" data-status={status}>
            {status}
          </span>
          <span className="catalog-seed-bar__summary">
            {isLoadingRecords
              ? "Refreshing records..."
              : `${recordsCount} ${recordsCount === 1 ? "record" : "records"} available`}
          </span>
          {showProgress && (
            <span className="catalog-seed-bar__counts">
              {processed}/{total} ({percent}%)
              {currentSource ? ` · ${currentSource}` : ""}
              {status === "completed" ? ` · +${seededCount} seeded, ${skippedCount} skipped` : ""}
            </span>
          )}
        </div>

        <button
          type="button"
          className="btn btn--primary catalog-seed-bar__button"
          onClick={onStartSeed}
          disabled={isRunning}
        >
          {isStarting
            ? "Starting..."
            : status === "running"
              ? "Seeding..."
              : recordsCount > 0 || status === "completed"
                ? "Re-seed catalog"
                : "Seed catalog"}
        </button>
      </div>

      {showProgress && (
        <div className="catalog-seed-bar__track-wrap">
          <div
            className="catalog-seed-bar__track"
            role="progressbar"
            aria-label="Catalog seed progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={percent}
          >
            <div
              className="catalog-seed-bar__fill"
              style={{ width: `${percent}%` }}
            />
          </div>
        </div>
      )}

      {displayError && (
        <p className="catalog-seed-bar__error" role="alert">
          {displayError}
        </p>
      )}
    </section>
  );
}

export default CatalogSeedBar;

//#endregion