/**
 * Main application controller for the Global Economic Intelligence Platform dashboard.
 */

window.GEI = window.GEI || {};

(function () {
  const state = {
    range: "10Y",
    economicData: null,
    metadata: null,
    pipelineStatus: null,
    qualityReport: null,
  };

  function formatNumber(val, seriesId) {
    if (val === null || val === undefined || Number.isNaN(val)) return "Unavailable";
    if (seriesId === "GDP") return `$${Number(val).toLocaleString(undefined, { maximumFractionDigits: 1 })}B`;
    if (seriesId === "CPIAUCSL") return Number(val).toFixed(2);
    if (seriesId === "DEXUSEU") return Number(val).toFixed(4);
    if (seriesId === "DEXINUS") return `₹${Number(val).toFixed(2)}`;
    return `${Number(val).toFixed(2)}%`;
  }

  function freshnessClass(status) {
    if (status === "FRESH") return "status-fresh";
    if (status === "STALE_WARNING") return "status-warn";
    if (status === "STALE_ERROR") return "status-fail";
    return "status-info";
  }

  function showBanner(type, text) {
    const banner = document.getElementById("global-banner");
    if (!banner) return;
    banner.className = `banner ${type === "error" ? "banner-error" : "banner-warn"}`;
    banner.textContent = text;
  }

  function renderHeaderStatus() {
    const badge = document.getElementById("pipeline-badge");
    const updated = document.getElementById("last-updated-text");
    const ps = state.pipelineStatus;
    if (!ps) return;

    const status = ps.status || "UNKNOWN";
    badge.textContent = `Pipeline: ${status}`;
    badge.className = "status-pill " + (
      status === "SUCCESS" ? "status-pass" : status === "PARTIAL_FAILURE" ? "status-warn" : "status-fail"
    );

    const ts = ps.last_successful_run || ps.completed_at;
    updated.textContent = ts ? `Last ETL Run: ${new Date(ts).toLocaleString()}` : "Last ETL Run: --";

    if (status !== "SUCCESS") {
      showBanner(
        status === "FAILED" ? "error" : "warn",
        `Pipeline reported ${status}. ${ps.preserved_previous_data ? "Previous valid datasets have been preserved." : ""}`
      );
    } else if (state.qualityReport && state.qualityReport.overall_status !== "PASS") {
      showBanner(
        "warn",
        `Data Quality status is ${state.qualityReport.overall_status} (Score: ${state.qualityReport.quality_score}/100). Check Pipeline Monitoring below.`
      );
    }
  }

  function renderKpis() {
    const grid = document.getElementById("kpi-grid");
    const indicators = (state.metadata && state.metadata.indicators) || [];
    if (!indicators.length) {
      grid.innerHTML = `<div class="empty-state">No indicator metadata available.</div>`;
      return;
    }

    const kpiOrder = [
      "FEDFUNDS",
      "DGS10",
      "CPI_YOY_INFLATION",
      "DEXINUS",
      "DEXUSEU",
      "UNRATE",
      "GDP",
      "APPROX_REAL_POLICY_RATE",
    ];

    const byId = Object.fromEntries(indicators.map((m) => [m.series_id, m]));
    grid.innerHTML = kpiOrder
      .map((sid) => {
        const m = byId[sid];
        if (!m) {
          return `
            <article class="kpi-card">
              <div class="kpi-top"><span class="kpi-id">${sid}</span><span class="status-pill status-fail">Unavailable</span></div>
              <div class="kpi-title">${sid}</div>
              <div class="kpi-value">Unavailable</div>
              <div class="kpi-meta"><span>No data</span><span>--</span></div>
            </article>`;
        }

        const hasPrev = m.latest_value !== null && m.previous_value !== null;
        const diff = hasPrev ? m.latest_value - m.previous_value : null;
        const diffClass = diff === null ? "delta-flat" : diff > 0 ? "delta-pos" : diff < 0 ? "delta-neg" : "delta-flat";
        const diffStr = diff === null ? "No prior" : `${diff >= 0 ? "+" : ""}${diff.toFixed(2)}`;
        const approxTag = sid === "APPROX_REAL_POLICY_RATE" ? " (Approx.)" : "";

        return `
          <article class="kpi-card">
            <div class="kpi-top">
              <span class="kpi-id">${m.series_id}</span>
              <span class="status-pill ${freshnessClass(m.data_freshness_status)}">${m.data_freshness_status}</span>
            </div>
            <div class="kpi-title">${m.indicator_name}${approxTag}</div>
            <div class="kpi-value">${formatNumber(m.latest_value, m.series_id)}</div>
            <div class="kpi-meta">
              <span class="${diffClass}">&Delta; ${diffStr}</span>
              <span>Obs: ${m.last_available_observation_date || "Unavailable"}</span>
            </div>
          </article>`;
      })
      .join("");
  }

  function getSeries(seriesId) {
    const all = (state.economicData && state.economicData.series) || {};
    return window.GEI.DataLoader.filterSeriesByRange(all[seriesId] || [], state.range);
  }

  function renderAllCharts() {
    const Charts = window.GEI.Charts;

    // B. Interest Rate Analytics
    const fed = getSeries("FEDFUNDS");
    const dgs10 = getSeries("DGS10");
    Charts.renderLine(
      "chart-rates-comparison",
      [
        { x: fed.map((p) => p.date), y: fed.map((p) => p.value), name: "FEDFUNDS", type: "scatter", mode: "lines", line: { color: "#38bdf8", width: 2.2 } },
        { x: dgs10.map((p) => p.date), y: dgs10.map((p) => p.value), name: "10Y Treasury (DGS10)", type: "scatter", mode: "lines", line: { color: "#818cf8", width: 2 } },
      ],
      "Percent (%)"
    );

    const realRate = getSeries("APPROX_REAL_POLICY_RATE");
    Charts.renderLine(
      "chart-real-rate",
      [
        { x: fed.map((p) => p.date), y: fed.map((p) => p.value), name: "FEDFUNDS (Nominal)", type: "scatter", mode: "lines", line: { color: "#38bdf8", width: 2 } },
        { x: realRate.map((p) => p.date), y: realRate.map((p) => p.value), name: "Approx. Real Policy Rate", type: "scatter", mode: "lines", line: { color: "#22c55e", width: 2.2 } },
      ],
      "Percent (%)",
      [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: 0, y1: 0, line: { color: "#64748b", width: 1, dash: "dot" } }]
    );

    // C. Inflation Analytics
    const cpiYoy = getSeries("CPI_YOY_INFLATION");
    Charts.renderLine(
      "chart-cpi-yoy",
      [{ x: cpiYoy.map((p) => p.date), y: cpiYoy.map((p) => p.value), name: "CPI YoY %", type: "scatter", mode: "lines", fill: "tozeroy", fillcolor: "rgba(245, 158, 11, 0.12)", line: { color: "#f59e0b", width: 2.2 } }],
      "YoY Inflation (%)",
      [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: 2, y1: 2, line: { color: "#22c55e", width: 1.2, dash: "dash" } }]
    );

    const cpiLevel = getSeries("CPIAUCSL");
    Charts.renderLine(
      "chart-cpi-level",
      [{ x: cpiLevel.map((p) => p.date), y: cpiLevel.map((p) => p.value), name: "CPIAUCSL", type: "scatter", mode: "lines", line: { color: "#fb923c", width: 2.2 } }],
      "Index (1982-84=100)"
    );

    // D. Currency Analytics
    const inr = getSeries("DEXINUS");
    const eur = getSeries("DEXUSEU");
    renderCurrencySummary(inr, eur);

    Charts.renderLine(
      "chart-dexinus",
      [{ x: inr.map((p) => p.date), y: inr.map((p) => p.value), name: "INR per USD", type: "scatter", mode: "lines", line: { color: "#38bdf8", width: 2 } }],
      "INR per USD"
    );

    Charts.renderLine(
      "chart-dexuseu",
      [{ x: eur.map((p) => p.date), y: eur.map((p) => p.value), name: "USD per EUR", type: "scatter", mode: "lines", line: { color: "#a78bfa", width: 2 } }],
      "USD per EUR"
    );

    // E. Employment Analytics
    const unrate = getSeries("UNRATE");
    Charts.renderLine(
      "chart-unrate",
      [{ x: unrate.map((p) => p.date), y: unrate.map((p) => p.value), name: "Unemployment Rate", type: "scatter", mode: "lines", fill: "tozeroy", fillcolor: "rgba(239, 68, 68, 0.1)", line: { color: "#f87171", width: 2.2 } }],
      "Percent (%)"
    );

    // F. GDP Analytics
    const gdp = getSeries("GDP");
    Charts.renderLine(
      "chart-gdp",
      [{ x: gdp.map((p) => p.date), y: gdp.map((p) => p.value), name: "Nominal GDP", type: "scatter", mode: "lines+markers", line: { color: "#22c55e", width: 2.2 }, marker: { size: 4 } }],
      "Billions of USD"
    );

    const gdpYoy = [];
    for (let i = 4; i < gdp.length; i++) {
      const prev = gdp[i - 4].value;
      const curr = gdp[i].value;
      if (prev > 0) {
        gdpYoy.push({ date: gdp[i].date, value: ((curr / prev) - 1) * 100 });
      }
    }
    Charts.renderBar(
      "chart-gdp-yoy",
      {
        x: gdpYoy.map((p) => p.date),
        y: gdpYoy.map((p) => Number(p.value.toFixed(2))),
        name: "GDP YoY %",
        type: "bar",
        marker: { color: gdpYoy.map((p) => (p.value >= 0 ? "#22c55e" : "#ef4444")) },
      },
      "YoY Nominal Change (%)"
    );
  }

  function renderCurrencySummary(inr, eur) {
    const strip = document.getElementById("currency-summary");
    if (!strip) return;
    const summarize = (arr, label, decimals) => {
      if (arr.length < 2) return `<div class="summary-item"><div class="summary-label">${label} (${state.range})</div><div class="summary-val">Insufficient data</div></div>`;
      const first = arr[0].value;
      const last = arr[arr.length - 1].value;
      const pct = ((last - first) / first) * 100;
      const cls = pct >= 0 ? "delta-pos" : "delta-neg";
      return `
        <div class="summary-item">
          <div class="summary-label">${label} (${state.range} Change)</div>
          <div class="summary-val ${cls}">${pct >= 0 ? "+" : ""}${pct.toFixed(2)}% (${first.toFixed(decimals)} &rarr; ${last.toFixed(decimals)})</div>
        </div>`;
    };
    strip.innerHTML = summarize(inr, "USD/INR", 2) + summarize(eur, "USD/EUR", 4);
  }

  function renderMonitoring() {
    const ps = state.pipelineStatus || {};
    const qr = state.qualityReport || {};
    const cards = document.getElementById("monitoring-cards");

    cards.innerHTML = `
      <div class="card"><div class="summary-label">Pipeline Status</div><div class="summary-val">${ps.status || "--"}</div></div>
      <div class="card"><div class="summary-label">Quality Score</div><div class="summary-val">${qr.quality_score !== undefined ? `${qr.quality_score}/100 (${qr.overall_status})` : "--"}</div></div>
      <div class="card"><div class="summary-label">Total Stored Records</div><div class="summary-val">${(ps.total_records || 0).toLocaleString()}</div></div>
      <div class="card"><div class="summary-label">Last Execution Duration</div><div class="summary-val">${ps.duration_seconds !== undefined ? `${ps.duration_seconds}s` : "--"}</div></div>
    `;

    const tbody = document.querySelector("#metadata-table tbody");
    const indicators = (state.metadata && state.metadata.indicators) || [];
    tbody.innerHTML = indicators
      .map(
        (m) => `
        <tr>
          <td><code>${m.series_id}</code></td>
          <td>${m.indicator_name}</td>
          <td>${m.native_frequency}</td>
          <td>${m.last_available_observation_date || "Unavailable"}</td>
          <td>${formatNumber(m.latest_value, m.series_id)}</td>
          <td>${m.record_count.toLocaleString()}</td>
          <td><span class="status-pill ${freshnessClass(m.data_freshness_status)}">${m.data_freshness_status}</span></td>
        </tr>`
      )
      .join("");

    const issuesEl = document.getElementById("quality-issues-list");
    const issues = qr.issues || [];
    if (!issues.length) {
      issuesEl.innerHTML = `<div class="empty-state">All 10 data quality checks passed with zero issues.</div>`;
    } else {
      issuesEl.innerHTML = issues
        .map((i) => {
          const cls = i.severity === "ERROR" ? "status-fail" : i.severity === "WARNING" ? "status-warn" : "status-info";
          return `<div class="issue-row"><span class="status-pill ${cls}">${i.severity}</span><strong>${i.check_name}</strong><span>${i.message}</span></div>`;
        })
        .join("");
    }
  }

  function setupExplorer() {
    const select = document.getElementById("explorer-series");
    const startInput = document.getElementById("explorer-start");
    const endInput = document.getElementById("explorer-end");
    const downloadBtn = document.getElementById("explorer-download-btn");

    const indicators = (state.metadata && state.metadata.indicators) || [];
    select.innerHTML = indicators
      .map((m) => `<option value="${m.series_id}">${m.series_id} &mdash; ${m.indicator_name}</option>`)
      .join("");

    const getFiltered = () => {
      const sid = select.value;
      const pts = ((state.economicData && state.economicData.series && state.economicData.series[sid]) || []);
      const s = startInput.value;
      const e = endInput.value;
      return pts.filter((p) => (!s || p.date >= s) && (!e || p.date <= e));
    };

    const refreshExplorer = () => {
      const sid = select.value;
      const meta = indicators.find((m) => m.series_id === sid);
      const units = meta ? meta.units : "";
      const filtered = getFiltered();
      const valid = filtered.filter((p) => p.value !== null && !p.is_missing);

      window.GEI.Charts.renderLine(
        "chart-explorer",
        [{ x: valid.map((p) => p.date), y: valid.map((p) => p.value), name: sid, type: "scatter", mode: "lines", line: { color: "#38bdf8", width: 2 } }],
        units
      );

      document.getElementById("explorer-count").textContent = filtered.length.toLocaleString();
      const tbody = document.querySelector("#explorer-table tbody");
      const recent = filtered.slice(-200).reverse();
      tbody.innerHTML = recent
        .map(
          (p) => `
          <tr>
            <td>${p.date}</td>
            <td><code>${sid}</code></td>
            <td>${p.value !== null ? p.value : "Missing (.)"}</td>
            <td>${units}</td>
            <td>${p.is_missing ? "Missing" : "Valid"}</td>
          </tr>`
        )
        .join("");
    };

    select.addEventListener("change", () => {
      const pts = ((state.economicData && state.economicData.series && state.economicData.series[select.value]) || []);
      if (pts.length) {
        startInput.value = pts[0].date;
        endInput.value = pts[pts.length - 1].date;
      }
      refreshExplorer();
    });
    startInput.addEventListener("change", refreshExplorer);
    endInput.addEventListener("change", refreshExplorer);

    downloadBtn.addEventListener("click", () => {
      const sid = select.value;
      const rows = getFiltered();
      const csv = ["date,series_id,value,is_missing"]
        .concat(rows.map((r) => `${r.date},${sid},${r.value === null ? "" : r.value},${r.is_missing}`))
        .join("\n");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${sid}_historical.csv`;
      a.click();
      URL.revokeObjectURL(url);
    });

    if (indicators.length) {
      select.dispatchEvent(new Event("change"));
    }
  }

  async function init() {
    document.querySelectorAll(".tf-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tf-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.range = btn.dataset.range;
        renderAllCharts();
      });
    });

    try {
      const data = await window.GEI.DataLoader.loadAll();
      state.economicData = data.economicData;
      state.metadata = data.metadata;
      state.pipelineStatus = data.pipelineStatus;
      state.qualityReport = data.qualityReport;

      renderHeaderStatus();
      renderKpis();
      renderAllCharts();
      renderMonitoring();
      setupExplorer();
    } catch (err) {
      console.error("Dashboard initialization error:", err);
      const badge = document.getElementById("pipeline-badge");
      badge.textContent = "Data Unavailable";
      badge.className = "status-pill status-fail";
      showBanner(
        "error",
        "Unable to load economic datasets. Run the ETL pipeline or ensure data/ JSON files are published."
      );
      document.getElementById("kpi-grid").innerHTML =
        `<div class="empty-state">Datasets not loaded yet. Please run the ETL pipeline first.</div>`;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
