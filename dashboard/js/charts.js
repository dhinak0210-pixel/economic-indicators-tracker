/**
 * Plotly.js chart rendering helpers for the dark navy financial theme.
 */

window.GEI = window.GEI || {};

window.GEI.Charts = {
  baseLayout(yTitle = "", extra = {}) {
    return Object.assign(
      {
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(14,23,41,0.55)",
        font: { color: "#cbd5e1", family: "Inter, system-ui, sans-serif", size: 12 },
        margin: { l: 52, r: 20, t: 18, b: 40 },
        xaxis: {
          gridcolor: "#1e293b",
          zerolinecolor: "#334155",
          showspikes: true,
          spikecolor: "#64748b",
        },
        yaxis: {
          title: yTitle,
          gridcolor: "#1e293b",
          zerolinecolor: "#334155",
        },
        legend: {
          orientation: "h",
          y: 1.12,
          x: 0,
          bgcolor: "rgba(0,0,0,0)",
        },
        hovermode: "x unified",
      },
      extra
    );
  },

  config() {
    return {
      responsive: true,
      displayModeBar: true,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
      displaylogo: false,
    };
  },

  renderEmpty(containerId, message = "No observations available for this indicator.") {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.innerHTML = `<div class="empty-state">${message}</div>`;
  },

  renderLine(containerId, traces, yTitle = "", shapes = []) {
    const el = document.getElementById(containerId);
    if (!el || typeof Plotly === "undefined") return;
    const hasData = traces.some((t) => t.x && t.x.length > 0);
    if (!hasData) {
      this.renderEmpty(containerId);
      return;
    }
    el.innerHTML = "";
    const layout = this.baseLayout(yTitle, shapes.length ? { shapes } : {});
    Plotly.newPlot(el, traces, layout, this.config());
  },

  renderBar(containerId, trace, yTitle = "") {
    const el = document.getElementById(containerId);
    if (!el || typeof Plotly === "undefined") return;
    if (!trace.x || trace.x.length === 0) {
      this.renderEmpty(containerId);
      return;
    }
    el.innerHTML = "";
    Plotly.newPlot(el, [trace], this.baseLayout(yTitle), this.config());
  },
};
