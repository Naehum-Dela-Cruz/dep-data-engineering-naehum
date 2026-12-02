"""Build the self-contained Week 22 dashboard at dashboard/index.html."""

import json
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

INPUT_CSV = Path("data/processed/masskara/analysis/master.csv")
OUTPUT_HTML = Path("dashboard/index.html")
REPO_URL = "https://github.com/Naehum-Dela-Cruz/dep-data-engineering-naehum"


def compute_dashboard_payload(csv_path: Path) -> dict:
    """Load master.csv and compute all KPIs, time series, cohort summaries, and lag correlations."""
    df = pd.read_csv(csv_path, parse_dates=["date_collected"])
    df = df.sort_values("date_collected").reset_index(drop=True)

    pre_fest = df[df["days_to_festival"] > 0].copy().reset_index(drop=True)

    # KPI 1: Festival Price Premium Ratio (FPPR %)
    pre_fest["flight_fppr_pct"] = (
        (pre_fest["flight_fest_median_price"] - pre_fest["flight_rolling_median_price"])
        / pre_fest["flight_rolling_median_price"]
        * 100.0
    )
    pre_fest["hotel_fppr_pct"] = (
        (pre_fest["hotel_fest_median_price"] - pre_fest["hotel_rolling_median_price"])
        / pre_fest["hotel_rolling_median_price"]
        * 100.0
    )

    # KPI 2: Lead-Time Booking Penalty Index (LBPI)
    advance_mask = pre_fest["days_to_festival"] > 20
    advance_min_baseline = float(pre_fest.loc[advance_mask, "flight_fest_min_price"].median())
    pre_fest["flight_lbpi"] = pre_fest["flight_fest_min_price"] / advance_min_baseline

    # Lead-time cohorts matching Week 17 & Week 18
    def assign_cohort(days: float) -> str:
        if days > 20:
            return "advance"
        if days >= 8:
            return "mid"
        return "surge"

    pre_fest["cohort_key"] = pre_fest["days_to_festival"].apply(assign_cohort)
    cohort_meta = [
        ("advance", "Advance (>20d)"),
        ("mid", "Mid (8-20d)"),
        ("surge", "Surge (<=7d)"),
    ]

    # 7-day rolling sum of Google Trends search index (require full 7-day window)
    pre_fest["trend_weekly_sum"] = (
        pre_fest["trend_search_score"].rolling(window=7, min_periods=7).sum()
    )

    # Time-series records for interactive Trends chart & cohort filtering
    records = []
    for _, row in pre_fest.iterrows():
        records.append(
            {
                "date": row["date_collected"].strftime("%Y-%m-%d"),
                "days_to_festival": int(row["days_to_festival"]),
                "cohort": row["cohort_key"],
                "trend_score": _clean_num(row["trend_search_score"]),
                "trend_weekly_sum": _clean_num(row["trend_weekly_sum"]),
                "trend_velocity_7d": _clean_num(row["trend_velocity_7d"] * 100.0)
                if pd.notna(row["trend_velocity_7d"])
                else None,
                "flight_min": _clean_num(row["flight_fest_min_price"]),
                "flight_median": _clean_num(row["flight_fest_median_price"]),
                "hotel_median": _clean_num(row["hotel_fest_median_price"]),
                "flight_fppr": _clean_num(row["flight_fppr_pct"]),
                "hotel_fppr": _clean_num(row["hotel_fppr_pct"]),
                "flight_lbpi": _clean_num(row["flight_lbpi"]),
                "flight_change_1d": _clean_num(row["flight_median_change_1d"]),
                "hotel_change_1d": _clean_num(row["hotel_median_change_1d"]),
            }
        )

    # Cohort summary (S1)
    cohorts = []
    for key, label in cohort_meta:
        sub = pre_fest[pre_fest["cohort_key"] == key]
        cohorts.append(
            {
                "key": key,
                "label": label,
                "n": int(len(sub)),
                "flight_fppr_median": _clean_num(sub["flight_fppr_pct"].median()),
                "hotel_fppr_median": _clean_num(sub["hotel_fppr_pct"].median()),
                "lbpi_median": _clean_num(sub["flight_lbpi"].median()),
                "lbpi_max": _clean_num(sub["flight_lbpi"].max()),
                "flight_min_median": _clean_num(sub["flight_fest_min_price"].median()),
                "flight_min_peak": _clean_num(sub["flight_fest_min_price"].max()),
                "flight_change_max": _clean_num(sub["flight_median_change_1d"].max()),
                "trend_mean": _clean_num(sub["trend_search_score"].mean()),
                "trend_max": _clean_num(sub["trend_search_score"].max()),
            }
        )

    # Lagged cross-correlation (S2)
    lags = []
    for lag in [0, 1, 2, 3]:
        col = "trend_search_score" if lag == 0 else f"trend_score_lag_{lag}d"
        sub_f = pre_fest.dropna(subset=["flight_fest_median_price", col])
        rho_f, p_f = spearmanr(sub_f[col], sub_f["flight_fest_median_price"])
        sub_h = pre_fest.dropna(subset=["hotel_fest_median_price", col])
        rho_h, p_h = spearmanr(sub_h[col], sub_h["hotel_fest_median_price"])
        lags.append(
            {
                "lag": f"{lag}d",
                "flight_rho": round(float(rho_f), 3),
                "flight_p": round(float(p_f), 4),
                "hotel_rho": round(float(rho_h), 3),
                "hotel_p": round(float(p_h), 4),
            }
        )

    return {
        "meta": {
            "start_date": pre_fest["date_collected"].min().strftime("%Y-%m-%d"),
            "end_date": pre_fest["date_collected"].max().strftime("%Y-%m-%d"),
            "observations": int(len(pre_fest)),
            "advance_min_baseline_php": round(advance_min_baseline, 2),
        },
        "records": records,
        "cohorts": cohorts,
        "lags": lags,
    }


def _clean_num(val) -> float | None:
    if pd.isna(val):
        return None
    return round(float(val), 2)


def render_html(payload: dict) -> str:
    """Render the self-contained dashboard HTML with embedded JSON payload."""
    data_json = json.dumps(payload)
    meta = payload["meta"]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>MassKara Festival Travel Price Surge &amp; Search Interest Tracker</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --flight: #1d4ed8;
      --hotel: #d97706;
      --trend: #0f766e;
      --surge: #dc2626;
      --accent-bg: #eff6ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 0;
      line-height: 1.5;
    }}
    .container {{
      max-width: 1180px;
      margin: 0 auto;
      padding: 1.75rem 1.25rem 3rem;
    }}
    header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 1rem;
      border-bottom: 2px solid var(--border);
      padding-bottom: 1rem;
      margin-bottom: 1.5rem;
    }}
    h1 {{
      font-size: 1.55rem;
      margin: 0 0 0.25rem;
      letter-spacing: -0.01em;
    }}
    .subtitle {{
      color: var(--muted);
      font-size: 0.92rem;
      margin: 0;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: center;
    }}
    .control-group {{
      display: inline-flex;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 2px;
    }}
    .control-group button {{
      border: none;
      background: transparent;
      color: var(--muted);
      font-size: 0.82rem;
      font-weight: 600;
      padding: 0.4rem 0.7rem;
      border-radius: 6px;
      cursor: pointer;
      transition: background 0.15s, color 0.15s;
    }}
    .control-group button.active {{
      background: var(--text);
      color: #ffffff;
    }}
    section {{
      margin-bottom: 1.75rem;
    }}
    .section-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      margin-bottom: 0.75rem;
    }}
    h2 {{
      font-size: 1.05rem;
      margin: 0;
      color: var(--text);
    }}
    .section-question {{
      font-size: 0.85rem;
      color: var(--muted);
      margin: 0;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 0.9rem;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1rem 1.1rem;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .kpi-label {{
      font-size: 0.78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--muted);
    }}
    .kpi-value {{
      font-size: 1.65rem;
      font-weight: 700;
      margin: 0.25rem 0 0.2rem;
      color: var(--text);
    }}
    .kpi-sub {{
      font-size: 0.8rem;
      color: var(--muted);
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1rem 1.1rem;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    .two-col {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 1rem;
    }}
    .chart-box {{
      width: 100%;
      height: 360px;
    }}
    .chart-box-sm {{
      width: 100%;
      height: 300px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 0.75rem;
      font-size: 0.84rem;
    }}
    th, td {{
      padding: 0.5rem 0.6rem;
      text-align: right;
      border-bottom: 1px solid var(--border);
    }}
    th:first-child, td:first-child {{
      text-align: left;
    }}
    th {{
      font-weight: 600;
      color: var(--muted);
      font-size: 0.78rem;
      text-transform: uppercase;
    }}
    tr.highlight-row {{
      background: var(--accent-bg);
      font-weight: 600;
    }}
    .insight-banner {{
      background: #eff6ff;
      border-left: 4px solid var(--flight);
      border-radius: 8px;
      padding: 1rem 1.25rem;
      font-size: 0.96rem;
    }}
    .insight-banner strong {{
      display: block;
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--flight);
      margin-bottom: 0.25rem;
    }}
    .guardrail {{
      font-size: 0.82rem;
      color: var(--muted);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.85rem 1rem;
    }}
    footer {{
      margin-top: 2rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
      font-size: 0.82rem;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.5rem;
    }}
    footer a {{
      color: var(--flight);
      text-decoration: none;
    }}
    footer a:hover {{
      text-decoration: underline;
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>MassKara Festival Travel Price Surge &amp; Search Interest Tracker</h1>
        <p class="subtitle">
          Pre-festival tracking ({meta["start_date"]} to {meta["end_date"]}, {meta["observations"]} daily observations)
          &middot; MNL&ndash;BCD Flights &amp; Bacolod Hotels vs. Google Trends
        </p>
      </div>
      <div class="controls">
        <div class="control-group" id="series-controls" aria-label="Series Toggle">
          <button data-series="both" class="active">Both</button>
          <button data-series="flights">Flights</button>
          <button data-series="hotels">Hotels</button>
        </div>
        <div class="control-group" id="cohort-controls" aria-label="Lead-Time Cohort Filter">
          <button data-cohort="all" class="active">All</button>
          <button data-cohort="advance">&gt;20d</button>
          <button data-cohort="mid">8&ndash;20d</button>
          <button data-cohort="surge">&le;7d</button>
        </div>
      </div>
    </header>

    <section>
      <div class="section-header">
        <h2>Section 1: Overview &mdash; Core KPIs</h2>
        <p class="section-question">Filtered by active lead-time cohort</p>
      </div>
      <div class="kpi-grid" id="kpi-grid"></div>
    </section>

    <section class="card">
      <div class="section-header">
        <div>
          <h2>Section 2: Trends &mdash; Search Interest vs. Travel Prices</h2>
          <p class="section-question">How do Google Trends search interest and MNL&ndash;BCD flight / BCD hotel prices move together as the festival approaches?</p>
        </div>
        <div class="controls">
          <div class="control-group" id="trends-controls" aria-label="Google Trends Metric">
            <button data-trendsmode="weekly" class="active">Trends: Weekly Sum</button>
            <button data-trendsmode="daily">Trends: Daily Index</button>
          </div>
          <div class="control-group" id="mode-controls" aria-label="Price Metric Mode">
            <button data-mode="raw" class="active">Raw Price (&#8369;)</button>
            <button data-mode="fppr">FPPR (%)</button>
          </div>
        </div>
      </div>
      <div id="trends-chart" class="chart-box"></div>
    </section>

    <section>
      <div class="two-col">
        <div class="card">
          <div class="section-header">
            <div>
              <h2>Section 3A: Lead-Time Cohort Comparison</h2>
              <p class="section-question">How do observed prices, premiums (FPPR %), and LBPI differ across booking windows?</p>
            </div>
          </div>
          <div id="cohort-chart" class="chart-box-sm"></div>
          <table id="cohort-table"></table>
        </div>

        <div class="card">
          <div class="section-header">
            <div>
              <h2>Section 3B: Lagged Cross-Correlation (0d&ndash;3d)</h2>
              <p class="section-question">Does a Google Trends spike precede price jumps by 1&ndash;3 days, or peak together?</p>
            </div>
          </div>
          <div id="lag-chart" class="chart-box-sm"></div>
          <table id="lag-table"></table>
        </div>
      </div>
    </section>

    <section>
      <div class="insight-banner">
        <strong>Section 4: Key Insight</strong>
        Google Trends search interest strongly tracks MNL&ndash;BCD airfare surges (Spearman &rho; = 0.610, p &lt; 0.001),
        while hotel rates hold a steady +6%&ndash;10% festival premium&mdash;so booking flights more than 14&ndash;20 days ahead
        avoids up to a 4.74&times; last-week minimum-fare penalty.
      </div>
    </section>

    <section class="guardrail">
      <strong>Data Source &amp; Scope Guardrail:</strong>
      Generated from <code>data/processed/masskara/analysis/master.csv</code> (SerpApi Google Flights, Google Hotels, and Google Trends scrapes).
      All metrics reflect <strong>observed quoted prices and Google Trends scores only</strong>. The dataset contains no seat/room inventory,
      booking volume, or capacity data (<code>quote_count</code> reflects the 20-result API pagination cap and is excluded).
    </section>

    <footer>
      <span>Built by Naehum Dela Cruz &middot; DEP Data Engineering Open Track 2026</span>
      <a href="{REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub Repository</a>
    </footer>
  </div>

  <script>
    const PAYLOAD = {data_json};
    const state = {{
      series: "both",
      cohort: "all",
      mode: "raw",
      trendsMode: "weekly"
    }};

    function median(arr) {{
      const clean = arr.filter(v => v !== null && !Number.isNaN(v)).sort((a, b) => a - b);
      if (!clean.length) return null;
      const mid = Math.floor(clean.length / 2);
      return clean.length % 2 !== 0 ? clean[mid] : (clean[mid - 1] + clean[mid]) / 2;
    }}

    function maxVal(arr) {{
      const clean = arr.filter(v => v !== null && !Number.isNaN(v));
      return clean.length ? Math.max(...clean) : null;
    }}

    function fmtPhp(v) {{
      if (v === null) return "N/A";
      const sign = v < 0 ? "-" : "";
      return sign + "&#8369;" + Math.round(Math.abs(v)).toLocaleString("en-US");
    }}

    function fmtSignedPhp(v) {{
      if (v === null) return "N/A";
      const sign = v > 0 ? "+" : (v < 0 ? "-" : "");
      return sign + "&#8369;" + Math.round(Math.abs(v)).toLocaleString("en-US");
    }}

    function fmtPct(v) {{
      if (v === null) return "N/A";
      const sign = v > 0 ? "+" : "";
      return sign + v.toFixed(1) + "%";
    }}

    function getFilteredRecords() {{
      if (state.cohort === "all") return PAYLOAD.records;
      return PAYLOAD.records.filter(r => r.cohort === state.cohort);
    }}

    function renderKPIs() {{
      const rows = getFilteredRecords();
      const lbpiMed = median(rows.map(r => r.flight_lbpi));
      const lbpiPeak = maxVal(rows.map(r => r.flight_lbpi));
      const minFarePeak = maxVal(rows.map(r => r.flight_min));
      const fFpprMed = median(rows.map(r => r.flight_fppr));
      const fFpprPeak = maxVal(rows.map(r => r.flight_fppr));
      const hFpprMed = median(rows.map(r => r.hotel_fppr));
      const hFpprPeak = maxVal(rows.map(r => r.hotel_fppr));
      const fJumpMax = maxVal(rows.map(r => r.flight_change_1d));
      const trendMed = median(rows.map(r => r.trend_score));
      const trendMax = maxVal(rows.map(r => r.trend_score));
      const velMax = maxVal(rows.map(r => r.trend_velocity_7d));

      const cards = [
        {{
          label: "LBPI (Min Fare Multiplier)",
          value: lbpiPeak !== null ? lbpiPeak.toFixed(2) + "x peak" : "N/A",
          sub: `Median ${{lbpiMed !== null ? lbpiMed.toFixed(2) + "x" : "N/A"}} vs &#8369;${{PAYLOAD.meta.advance_min_baseline_php.toLocaleString()}} baseline (max ${{fmtPhp(minFarePeak)}})`
        }},
        {{
          label: "Flight Premium (FPPR %)",
          value: fmtPct(fFpprMed),
          sub: `Median vs. rolling baseline (peak ${{fmtPct(fFpprPeak)}})`
        }},
        {{
          label: "Hotel Premium (FPPR %)",
          value: fmtPct(hFpprMed),
          sub: `Median vs. rolling baseline (peak ${{fmtPct(hFpprPeak)}})`
        }},
        {{
          label: "Peak Daily Flight Surge (Δ1d)",
          value: fmtSignedPhp(fJumpMax),
          sub: "Largest overnight median airfare jump"
        }},
        {{
          label: "Median Search Score & 7d Velocity",
          value: trendMed !== null ? `${{trendMed.toFixed(1)}} / 100` : "N/A",
          sub: `Peak ${{trendMax !== null ? Math.round(trendMax) : "N/A"}} | Peak 7d velocity: ${{fmtPct(velMax)}}`
        }}
      ];

      document.getElementById("kpi-grid").innerHTML = cards.map(c => `
        <div class="kpi-card">
          <div class="kpi-label">${{c.label}}</div>
          <div class="kpi-value">${{c.value}}</div>
          <div class="kpi-sub">${{c.sub}}</div>
        </div>
      `).join("");
    }}

    function renderTrends() {{
      const rows = getFilteredRecords();
      const dates = rows.map(r => r.date);
      const traces = [];

      const showFlights = state.series === "both" || state.series === "flights";
      const showHotels = state.series === "both" || state.series === "hotels";
      const isFppr = state.mode === "fppr";

      if (showFlights) {{
        traces.push({{
          x: dates,
          y: rows.map(r => isFppr ? r.flight_fppr : r.flight_median),
          name: isFppr ? "Flight FPPR (%)" : "Flight Median (₱)",
          type: "scatter",
          mode: "lines+markers",
          marker: {{ size: 5 }},
          line: {{ color: "#1d4ed8", width: 2.5 }}
        }});
      }}

      if (showHotels) {{
        traces.push({{
          x: dates,
          y: rows.map(r => isFppr ? r.hotel_fppr : r.hotel_median),
          name: isFppr ? "Hotel FPPR (%)" : "Hotel Median (₱)",
          type: "scatter",
          mode: "lines+markers",
          marker: {{ size: 5 }},
          line: {{ color: "#d97706", width: 2.5, dash: "dot" }}
        }});
      }}

      const isWeekly = state.trendsMode === "weekly";

      traces.push({{
        x: dates,
        y: rows.map(r => isWeekly ? r.trend_weekly_sum : r.trend_score),
        name: isWeekly ? "Google Trends (7d Rolling Sum)" : "Google Trends (Daily 0-100)",
        type: "scatter",
        mode: "lines",
        yaxis: "y2",
        line: {{ color: "#0f766e", width: 2 }},
        fill: "tozeroy",
        fillcolor: "rgba(15, 118, 110, 0.08)"
      }});

      const layout = {{
        margin: {{ t: 20, r: 55, b: 45, l: 60 }},
        hovermode: "x unified",
        legend: {{ orientation: "h", y: 1.12 }},
        xaxis: {{ title: "Collection Date" }},
        yaxis: {{
          title: isFppr ? "Festival Price Premium (%)" : "Median Quoted Price (₱)",
          zeroline: isFppr
        }},
        yaxis2: {{
          title: isWeekly ? "Google Trends (7d Rolling Sum)" : "Google Trends Index (0-100)",
          overlaying: "y",
          side: "right",
          ...(isWeekly ? {{ rangemode: "tozero" }} : {{ range: [0, 105] }}),
          showgrid: false
        }}
      }};

      Plotly.newPlot("trends-chart", traces, layout, {{ responsive: true, displayModeBar: false }});
    }}

    function renderCohorts() {{
      const labels = PAYLOAD.cohorts.map(c => c.label);
      const opacities = PAYLOAD.cohorts.map(c =>
        state.cohort === "all" || state.cohort === c.key ? 1.0 : 0.3
      );
      const traces = [];

      if (state.series === "both" || state.series === "flights") {{
        traces.push({{
          x: labels,
          y: PAYLOAD.cohorts.map(c => c.flight_fppr_median),
          name: "Flight Median FPPR (%)",
          type: "bar",
          marker: {{ color: "#1d4ed8", opacity: opacities }}
        }});
      }}

      if (state.series === "both" || state.series === "hotels") {{
        traces.push({{
          x: labels,
          y: PAYLOAD.cohorts.map(c => c.hotel_fppr_median),
          name: "Hotel Median FPPR (%)",
          type: "bar",
          marker: {{ color: "#d97706", opacity: opacities }}
        }});
      }}

      const layout = {{
        barmode: "group",
        margin: {{ t: 15, r: 20, b: 40, l: 50 }},
        legend: {{ orientation: "h", y: 1.15 }},
        yaxis: {{ title: "Median FPPR (%)", zeroline: true }}
      }};

      Plotly.newPlot("cohort-chart", traces, layout, {{ responsive: true, displayModeBar: false }});

      const tbody = PAYLOAD.cohorts.map(c => `
        <tr class="${{state.cohort === c.key ? "highlight-row" : ""}}">
          <td>${{c.label}} (n=${{c.n}})</td>
          <td>${{fmtPct(c.flight_fppr_median)}}</td>
          <td>${{fmtPct(c.hotel_fppr_median)}}</td>
          <td>${{c.lbpi_median.toFixed(2)}}x (max ${{c.lbpi_max.toFixed(2)}}x)</td>
          <td>${{c.trend_mean.toFixed(1)}}</td>
        </tr>
      `).join("");

      document.getElementById("cohort-table").innerHTML = `
        <thead>
          <tr>
            <th>Cohort</th>
            <th>Flight FPPR</th>
            <th>Hotel FPPR</th>
            <th>Flight LBPI</th>
            <th>Avg Trends</th>
          </tr>
        </thead>
        <tbody>${{tbody}}</tbody>
      `;
    }}

    function renderLags() {{
      const labels = PAYLOAD.lags.map(l => l.lag + " Lag");
      const traces = [];

      if (state.series === "both" || state.series === "flights") {{
        traces.push({{
          x: labels,
          y: PAYLOAD.lags.map(l => l.flight_rho),
          name: "Flights Spearman ρ",
          type: "bar",
          marker: {{ color: "#1d4ed8" }}
        }});
      }}

      if (state.series === "both" || state.series === "hotels") {{
        traces.push({{
          x: labels,
          y: PAYLOAD.lags.map(l => l.hotel_rho),
          name: "Hotels Spearman ρ",
          type: "bar",
          marker: {{ color: "#d97706" }}
        }});
      }}

      const layout = {{
        barmode: "group",
        margin: {{ t: 15, r: 20, b: 40, l: 50 }},
        legend: {{ orientation: "h", y: 1.15 }},
        yaxis: {{ title: "Spearman ρ", range: [0, 0.75] }}
      }};

      Plotly.newPlot("lag-chart", traces, layout, {{ responsive: true, displayModeBar: false }});

      const tbody = PAYLOAD.lags.map(l => `
        <tr>
          <td>${{l.lag}}</td>
          <td>${{l.flight_rho.toFixed(3)}}</td>
          <td>${{l.flight_p < 0.001 ? "&lt;0.001***" : l.flight_p.toFixed(3)}}</td>
          <td>${{l.hotel_rho.toFixed(3)}}</td>
          <td>${{l.hotel_p.toFixed(3)}}</td>
        </tr>
      `).join("");

      document.getElementById("lag-table").innerHTML = `
        <thead>
          <tr>
            <th>Lag</th>
            <th>Flight ρ</th>
            <th>Flight p</th>
            <th>Hotel ρ</th>
            <th>Hotel p</th>
          </tr>
        </thead>
        <tbody>${{tbody}}</tbody>
      `;
    }}

    function renderAll() {{
      renderKPIs();
      renderTrends();
      renderCohorts();
      renderLags();
    }}

    function bindGroup(id, stateKey, dataAttr) {{
      const el = document.getElementById(id);
      el.querySelectorAll("button").forEach(btn => {{
        btn.addEventListener("click", () => {{
          el.querySelectorAll("button").forEach(b => b.classList.remove("active"));
          btn.classList.add("active");
          state[stateKey] = btn.dataset[dataAttr || stateKey];
          renderAll();
        }});
      }});
    }}

    bindGroup("series-controls", "series");
    bindGroup("cohort-controls", "cohort");
    bindGroup("mode-controls", "mode");
    bindGroup("trends-controls", "trendsMode", "trendsmode");
    renderAll();
  </script>
</body>
</html>
"""


def main() -> None:
    payload = compute_dashboard_payload(INPUT_CSV)
    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(render_html(payload), encoding="utf-8")
    print(f"Generated {OUTPUT_HTML} from {INPUT_CSV} ({payload['meta']['observations']} pre-festival rows).")


if __name__ == "__main__":
    main()
