/**
 * Data loader for the Global Economic Intelligence Platform.
 * Fetches static generated JSON datasets using relative paths (compatible with GitHub Pages).
 */

window.GEI = window.GEI || {};

window.GEI.DataLoader = {
  async fetchJson(path) {
    const response = await fetch(path, { cache: "no-store" });
    if (!response.ok) {
      throw new Error(`Failed to fetch ${path}: HTTP ${response.status}`);
    }
    return response.json();
  },

  async loadAll() {
    const base = "./data";
    const [economicData, metadata, pipelineStatus, qualityReport] = await Promise.all([
      this.fetchJson(`${base}/processed/economic_data.json`),
      this.fetchJson(`${base}/metadata/indicators_metadata.json`),
      this.fetchJson(`${base}/metadata/pipeline_status.json`),
      this.fetchJson(`${base}/metadata/quality_report.json`),
    ]);

    return {
      economicData,
      metadata,
      pipelineStatus,
      qualityReport,
    };
  },

  filterSeriesByRange(points, rangeKey) {
    if (!Array.isArray(points) || points.length === 0) return [];
    const valid = points.filter((p) => p.value !== null && p.value !== undefined && !p.is_missing);
    if (rangeKey === "ALL" || valid.length === 0) return valid;

    const latestDate = new Date(valid[valid.length - 1].date + "T00:00:00Z");
    const yearsMap = { "1Y": 1, "5Y": 5, "10Y": 10 };
    const years = yearsMap[rangeKey] || 10;
    const cutoff = new Date(latestDate);
    cutoff.setUTCFullYear(cutoff.getUTCFullYear() - years);
    const cutoffIso = cutoff.toISOString().slice(0, 10);

    return valid.filter((p) => p.date >= cutoffIso);
  },
};
