/**
 * Data loader for the Global Economic Intelligence Platform.
 * Fetches compact dashboard_series.json (~93% smaller than economic_data.json)
 * and caches it in localStorage keyed by metadata.generated_at, with graceful fallback.
 */

window.GEI = window.GEI || {};

window.GEI.DataLoader = {
  CACHE_PREFIX: "gei_dashboard_series_v1:",

  async fetchJson(path, cacheMode = "no-store") {
    const response = await fetch(path, { cache: cacheMode });
    if (!response.ok) {
      throw new Error(`Failed to fetch ${path}: HTTP ${response.status}`);
    }
    return response.json();
  },

  normalizeSeriesPayload(rawPayload) {
    if (!rawPayload || !rawPayload.series) {
      return { series: {} };
    }
    const normalized = {};
    for (const [seriesId, points] of Object.entries(rawPayload.series)) {
      normalized[seriesId] = (points || []).map((pt) => {
        if (Array.isArray(pt)) {
          const val = pt[1];
          return {
            date: pt[0],
            value: val,
            is_missing: val === null || val === undefined,
          };
        }
        return pt;
      });
    }
    return Object.assign({}, rawPayload, { series: normalized });
  },

  readCachedSeries(versionKey) {
    try {
      if (!versionKey || typeof window.localStorage === "undefined") return null;
      const raw = window.localStorage.getItem(this.CACHE_PREFIX + versionKey);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },

  writeCachedSeries(versionKey, payload) {
    try {
      if (!versionKey || typeof window.localStorage === "undefined") return;
      // Prune older cache entries before storing the latest snapshot
      for (let i = window.localStorage.length - 1; i >= 0; i--) {
        const k = window.localStorage.key(i);
        if (k && k.startsWith(this.CACHE_PREFIX) && k !== this.CACHE_PREFIX + versionKey) {
          window.localStorage.removeItem(k);
        }
      }
      window.localStorage.setItem(this.CACHE_PREFIX + versionKey, JSON.stringify(payload));
    } catch {
      // Ignore quota or private-browsing storage errors
    }
  },

  async loadSeriesData(base, versionKey) {
    const cached = this.readCachedSeries(versionKey);
    if (cached && cached.series) {
      return this.normalizeSeriesPayload(cached);
    }

    let rawSeries;
    try {
      rawSeries = await this.fetchJson(`${base}/processed/dashboard_series.json`, "default");
    } catch {
      rawSeries = await this.fetchJson(`${base}/processed/economic_data.json`, "default");
    }
    this.writeCachedSeries(versionKey, rawSeries);
    return this.normalizeSeriesPayload(rawSeries);
  },

  async loadAll() {
    const base = "./data";
    const [metadata, pipelineStatus, qualityReport] = await Promise.all([
      this.fetchJson(`${base}/metadata/indicators_metadata.json`, "no-store"),
      this.fetchJson(`${base}/metadata/pipeline_status.json`, "no-store"),
      this.fetchJson(`${base}/metadata/quality_report.json`, "no-store"),
    ]);

    const versionKey = (metadata && metadata.generated_at) || (pipelineStatus && pipelineStatus.completed_at) || "";
    const economicData = await this.loadSeriesData(base, versionKey);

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
