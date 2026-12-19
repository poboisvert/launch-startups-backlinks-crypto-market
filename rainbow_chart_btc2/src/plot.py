import json
from datetime import timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from matplotlib.ticker import FuncFormatter

from data import log_func

# Define constants
COLORS_LABELS = {
    "#c00200": "Maximum bubble territory",
    "#d64018": "Sell. Seriously, SELL!",
    "#ed7d31": "FOMO Intensifies",
    "#f6b45a": "Is this a bubble?",
    "#feeb84": "HODL!",
    "#b1d580": "Still cheap",
    "#63be7b": "Accumulate",
    "#54989f": "BUY!",
    "#4472c4": "Fire sale!",
}
BAND_WIDTH = 0.3
NUM_BANDS = 9
FIGURE_SIZE = (15, 7)
BACKGROUND_COLOR = "#0d1117"
PLOT_SURFACE = "#161b22"
GRID_COLOR = "rgba(48, 54, 61, 0.55)"
TEXT_COLOR = "#e6edf3"
MUTED_TEXT = "#8b949e"
ACCENT_COLOR = "#f7931a"
PRICE_LINE_COLOR = "#000000"
PRICE_LINE_HALO = "#ffffff"
EXTEND_MONTHS = 9
PLOTLY_BOTTOM_MARGIN = 148
HTML_PAPER = "#f6f3ec"
HTML_PLOT = "#fffdf8"
HTML_TEXT = "#1c1917"
HTML_MUTED = "#57534e"
HTML_GRID = "rgba(28, 25, 23, 0.12)"

HALVING_DATES = [
    pd.Timestamp("2012-11-28"),
    pd.Timestamp("2016-07-09"),
    pd.Timestamp("2020-05-11"),
    pd.Timestamp("2024-04-20"),
]


def format_price(y: float) -> str:
    """Format a USD price for tooltips and labels."""
    if y < 1:
        return f"${y:.2f}"
    if y < 10:
        return f"${y:.1f}"
    if y < 1_000:
        return f"${int(y):,}"
    if y < 1_000_000:
        s = f"${y / 1_000:.1f}K"
        return s.replace(".0K", "K")
    s = f"${y / 1_000_000:.1f}M"
    return s.replace(".0M", "M")


def compute_bands(raw_data, popt, num_bands=NUM_BANDS, band_width=BAND_WIDTH):
    """
    Compute rainbow band bounds over an extended date range.

    Returns:
        extended_dates (pd.Series): Dates including forward projection.
        bands (list[dict]): Each dict has label, color, lower, upper (numpy arrays).
    """
    extended_dates = extend_dates(raw_data)
    extended_xdata = np.arange(1, len(extended_dates) + 1)
    extended_fitted_ydata = log_func(extended_xdata, *popt)

    colors = list(COLORS_LABELS.keys())[::-1]
    labels = list(COLORS_LABELS.values())[::-1]
    i_decrease = 1.5
    bands = []
    for i in range(num_bands):
        lower = np.exp(
            extended_fitted_ydata + (i - i_decrease) * band_width - band_width
        )
        upper = np.exp(extended_fitted_ydata + (i - i_decrease) * band_width)
        bands.append(
            {
                "label": labels[i],
                "color": colors[i],
                "lower": lower,
                "upper": upper,
            }
        )
    return extended_dates, bands


def band_at_price(price: float, bands: list[dict], index: int = -1) -> str | None:
    """Return the band label for a price on the last (or given) day index."""
    for band in bands:
        if band["lower"][index] <= price <= band["upper"][index]:
            return band["label"]
    return None


def interactive_plot_post_script() -> str:
    """Chart shows date only on hover; bottom bar shows all band/BTC details."""
    return r"""
(function () {
  var gd = document.querySelector('.plotly-graph-div');
  if (!gd) return;

  var wrap = gd.closest('.chart-frame') || gd.parentElement;
  var dateLabel = document.getElementById('btc-rainbow-date-label');
  var bar = document.getElementById('btc-rainbow-hover-bar');
  if (!dateLabel || !bar) return;

  function formatDate(x) {
    return new Date(x).toLocaleDateString('en-US', {
      year: 'numeric', month: 'short', day: 'numeric'
    });
  }

  function bandChip(name, color, lower, upper) {
    var chip = document.createElement('span');
    chip.className = 'band-chip';
    chip.style.setProperty('--band-color', color);
    var label = document.createElement('b');
    label.textContent = name;
    chip.appendChild(label);
    chip.appendChild(document.createTextNode(' ' + lower + ' – ' + upper));
    return chip;
  }

  function btcChip(text) {
    var chip = document.createElement('span');
    chip.className = 'btc-chip';
    chip.textContent = text;
    return chip;
  }

  function setBar(nodes) {
    bar.replaceChildren.apply(bar, nodes);
  }

  function renderFromPoints(pts) {
    var chips = [];
    var bands = [];
    pts.forEach(function (p) {
      var name = p.data.name;
      var cd = p.customdata;
      if (name === 'BTC Price' && typeof cd === 'string') {
        chips.unshift(btcChip(cd));
      } else if (name && Array.isArray(cd) && cd.length >= 2) {
        bands.push({
          rank: p.data.legendrank != null ? p.data.legendrank : 0,
          node: bandChip(name, p.data.fillcolor || '#57534e', cd[1], cd[0])
        });
      }
    });
    bands.sort(function (a, b) { return a.rank - b.rank; });
    bands.forEach(function (b) { chips.push(b.node); });
    return chips;
  }

  function renderLatest() {
    var m = gd.layout.meta || {};
    var chips = [];
    if (m.latest_price) {
      var btcText = 'BTC ' + m.latest_price;
      btcText += ' · ' + (m.latest_band || 'Outside the rainbow bands');
      chips.push(btcChip(btcText));
    }
    try {
      var bands = JSON.parse(m.latest_bands || '[]');
      bands.forEach(function (b) {
        chips.push(bandChip(b.label, b.color, b.lower, b.upper));
      });
    } catch (e) {}
    if (!chips.length) {
      var empty = document.createElement('span');
      empty.className = 'hover-hint';
      empty.textContent = 'Hover the chart to inspect band prices';
      chips.push(empty);
    }
    return chips;
  }

  var baseShapes = [];
  setTimeout(function () {
    baseShapes = (gd.layout.shapes || []).slice();
  }, 0);

  function hoverLine(x) {
    return [{
      type: 'line', xref: 'x', yref: 'paper',
      x0: x, x1: x, y0: 0, y1: 1,
      line: { color: 'rgba(139,148,158,0.45)', width: 1, dash: 'dot' }
    }];
  }

  function onHover(ev) {
    if (!ev.points || !ev.points.length) return;
    var x = ev.points[0].x;
    dateLabel.textContent = formatDate(x);
    dateLabel.hidden = false;
    setBar(renderFromPoints(ev.points));
    Plotly.relayout(gd, { shapes: baseShapes.concat(hoverLine(x)) });
  }

  function onUnhover() {
    dateLabel.hidden = true;
    setBar(renderLatest());
    Plotly.relayout(gd, { shapes: baseShapes });
  }

  setBar(renderLatest());
  gd.on('plotly_hover', onHover);
  gd.on('plotly_unhover', onUnhover);
  function fitChart() {
    if (!window.Plotly || !Plotly.Plots) return;
    var narrow = window.matchMedia('(max-width: 40rem)').matches;
    Plotly.relayout(gd, {
      showlegend: !narrow,
      'margin.b': narrow ? 56 : 132,
      'margin.l': narrow ? 48 : 64,
      'margin.t': narrow ? 28 : 36
    });
    Plotly.Plots.resize(gd);
  }
  fitChart();
  window.addEventListener('resize', fitChart);
  if (wrap) wrap.classList.add('is-ready');
})();
"""


def _yearly_summary_rows(raw_data) -> str:
    """Build yearly OHLC-style rows for the accessible chart table."""
    if raw_data is None or raw_data.empty:
        return ""
    frame = raw_data.copy()
    frame["Date"] = pd.to_datetime(frame["Date"])
    rows = []
    for year, group in frame.groupby(frame["Date"].dt.year):
        rows.append(
            "<tr>"
            f'<th scope="row">{int(year)}</th>'
            f"<td>{format_price(float(group['Value'].iloc[0]))}</td>"
            f"<td>{format_price(float(group['Value'].max()))}</td>"
            f"<td>{format_price(float(group['Value'].min()))}</td>"
            f"<td>{format_price(float(group['Value'].iloc[-1]))}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _chart_page_html(plot_html: str, fig, raw_data=None) -> str:
    meta = fig.layout.meta or {}
    latest_date = meta.get("latest_date") or ""
    latest_price = meta.get("latest_price") or ""
    latest_band = meta.get("latest_band") or "Outside the rainbow bands"
    table_rows = _yearly_summary_rows(raw_data)
    status = f"BTC {latest_price}"
    if latest_date:
        status += f" · {latest_date}"
    status += f" · {latest_band}"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>Bitcoin Rainbow Chart</title>
  <style>
    :root {{
      --paper-light: #f6f3ec;
      --paper-dark: #141210;
      --surface-light: #fffdf8;
      --surface-dark: #1c1917;
      --text-light: #1c1917;
      --text-dark: #f5f0e8;
      --muted-light: #57534e;
      --muted-dark: #c4bbb0;
      --line-light: #d6d0c6;
      --line-dark: #44403c;
      --focus-light: #1c1917;
      --focus-dark: #f5f0e8;
      --scrollbar-thumb-light: #6b6560;
      --scrollbar-track-light: #ebe6dc;
      --scrollbar-thumb-dark: #a8a29e;
      --scrollbar-track-dark: #292524;
      --paper: var(--paper-light);
      --surface: var(--surface-light);
      --text: var(--text-light);
      --muted: var(--muted-light);
      --line: var(--line-light);
      --focus: var(--focus-light);
      --scrollbar-thumb: var(--scrollbar-thumb-light);
      --scrollbar-track: var(--scrollbar-track-light);
      color-scheme: light dark;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --paper: var(--paper-dark);
        --surface: var(--surface-dark);
        --text: var(--text-dark);
        --muted: var(--muted-dark);
        --line: var(--line-dark);
        --focus: var(--focus-dark);
        --scrollbar-thumb: var(--scrollbar-thumb-dark);
        --scrollbar-track: var(--scrollbar-track-dark);
      }}
    }}
    @supports (color: light-dark(white, black)) {{
      :root {{
        --paper: light-dark(var(--paper-light), var(--paper-dark));
        --surface: light-dark(var(--surface-light), var(--surface-dark));
        --text: light-dark(var(--text-light), var(--text-dark));
        --muted: light-dark(var(--muted-light), var(--muted-dark));
        --line: light-dark(var(--line-light), var(--line-dark));
        --focus: light-dark(var(--focus-light), var(--focus-dark));
        --scrollbar-thumb: light-dark(var(--scrollbar-thumb-light), var(--scrollbar-thumb-dark));
        --scrollbar-track: light-dark(var(--scrollbar-track-light), var(--scrollbar-track-dark));
      }}
    }}
    html {{
      color-scheme: light dark;
      background: var(--paper);
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
      scroll-padding-bottom: calc(10.5rem + env(safe-area-inset-bottom, 0px));
    }}
    body {{
      margin: 0;
      min-block-size: 100dvb;
      padding-block-end: calc(10.5rem + env(safe-area-inset-bottom, 0px));
      background: var(--paper);
      color: var(--text);
      font: 1rem/1.5 system-ui, -apple-system, sans-serif;
      overflow-wrap: break-word;
    }}
    .skip-link {{
      position: absolute;
      inset-inline-start: 0.75rem;
      inset-block-start: 0.75rem;
      padding: 0.5rem 0.75rem;
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--line);
    }}
    .skip-link:where(:not(:focus-within, :active)) {{
      position: absolute !important;
      clip-path: inset(50%) !important;
      overflow: hidden !important;
      width: 1px !important;
      height: 1px !important;
      margin: -1px !important;
      padding: 0 !important;
      border: 0 !important;
      white-space: nowrap !important;
    }}
    header, main, footer {{
      width: min(100% - 2rem, 78rem);
      margin-inline: auto;
    }}
    header {{
      padding-block: 1.25rem 0.5rem;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(1.5rem, 1.1rem + 1.6vw, 2.25rem);
      line-height: 1.15;
      text-wrap: balance;
    }}
    .status {{
      margin: 0.4rem 0 0;
      color: var(--muted);
      text-wrap: pretty;
    }}
    .chart-frame {{
      position: relative;
      margin-block: 1rem;
      margin-inline: 0;
      inline-size: 100%;
      background: #fffdf8;
      color-scheme: light;
      border: 1px solid var(--line);
      min-block-size: calc(100dvb - 18.5rem);
      margin-block-end: 0.5rem;
    }}
    .chart-frame .plotly-graph-div {{
      width: 100% !important;
      height: calc(100dvb - 18.5rem) !important;
    }}
    .chart-frame figcaption {{
      padding: 0.7rem 0.9rem 0.15rem;
    }}
    #btc-rainbow-date-label {{
      position: absolute;
      top: 3.4rem;
      left: 50%;
      translate: -50% 0;
      z-index: 2;
      padding: 0.35rem 0.8rem;
      border: 1px solid #d6d0c6;
      background: #fffdf8;
      color: #1c1917;
      font-weight: 650;
      pointer-events: none;
      white-space: nowrap;
    }}
    figcaption, footer, .table-note {{
      color: var(--muted);
      font-size: 0.95rem;
    }}
    details {{
      margin-block: 1.25rem 1.5rem;
      background: var(--surface);
      border: 1px solid var(--line);
      padding: 0.75rem 1rem 1rem;
    }}
    summary {{
      cursor: pointer;
      font-weight: 650;
      min-block-size: 1.5rem;
    }}
    .table-scroll {{
      overflow: auto;
      margin-block-start: 0.75rem;
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-variant-numeric: tabular-nums;
    }}
    caption {{
      text-align: start;
      font-weight: 650;
      margin-block-end: 0.5rem;
    }}
    th, td {{
      text-align: end;
      padding: 0.4rem 0.55rem;
      border-bottom: 1px solid var(--line);
    }}
    th[scope="row"], th[scope="col"]:first-child {{
      text-align: start;
    }}
    #btc-rainbow-hover-bar {{
      position: fixed;
      inset-inline: 0;
      bottom: 0;
      z-index: 10;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.4rem 0.9rem;
      max-block-size: 9.5rem;
      overflow: auto;
      padding: 0.7rem 1rem max(0.8rem, env(safe-area-inset-bottom, 0px));
      padding-inline: max(1rem, env(safe-area-inset-left, 0px)) max(1rem, env(safe-area-inset-right, 0px));
      background: var(--surface);
      color: var(--text);
      border-top: 1px solid var(--line);
      font-size: 0.8rem;
      scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
    }}
    .band-chip, .btc-chip {{
      white-space: nowrap;
      border-inline-start: 3px solid var(--band-color, #000);
      padding-inline-start: 0.5rem;
    }}
    .btc-chip {{
      font-weight: 700;
      color: #000;
      border-inline-start-color: #000;
      background: #fff;
      padding: 0.15rem 0.45rem 0.15rem 0.5rem;
    }}
    .hover-hint {{ color: var(--muted); }}
    .hovertext, .hoverlayer .nums {{ display: none !important; }}
    :where(a, button, summary):focus-visible {{
      outline: 3px solid var(--focus);
      outline-offset: 3px;
    }}
    @media (max-width: 40rem) {{
      header, main, footer {{
        width: min(100% - 1.25rem, 78rem);
      }}
      .chart-frame .plotly-graph-div {{
        height: min(62dvb, 28rem) !important;
      }}
      #btc-rainbow-hover-bar {{
        max-block-size: 8.5rem;
      }}
    }}
    @media (forced-colors: active) {{
      .chart-frame, details, #btc-rainbow-hover-bar {{
        border-color: CanvasText;
      }}
      .btc-chip, .band-chip {{
        border-inline-start-color: CanvasText;
        color: CanvasText;
        background: Canvas;
      }}
    }}
  </style>
</head>
<body>
  <div id="btc-rainbow-hover-bar" aria-label="Band prices for the selected date"></div>
  <a class="skip-link" href="#chart-heading">Skip to chart</a>
  <header>
    <h1 id="chart-heading" tabindex="-1">Bitcoin Rainbow Chart</h1>
    <p class="status">{status}</p>
  </header>
  <main>
    <figure class="chart-frame">
      <figcaption>Daily BTC/USD close on a log scale, with rainbow bands extended about nine months ahead. Hover or tap a date to read each band’s price range. The black line is the Bitcoin price.</figcaption>
      <div id="btc-rainbow-date-label" hidden></div>
      {plot_html}
    </figure>
    <details>
      <summary>Yearly price table</summary>
      <p class="table-note">Open, high, low, and close for each calendar year in the chart data.</p>
      <div class="table-scroll" role="region" aria-label="Yearly Bitcoin prices" tabindex="0">
        <table>
          <caption>Bitcoin yearly prices in USD</caption>
          <thead>
            <tr>
              <th scope="col">Year</th>
              <th scope="col">Open</th>
              <th scope="col">High</th>
              <th scope="col">Low</th>
              <th scope="col">Close</th>
            </tr>
          </thead>
          <tbody>
            {table_rows}
          </tbody>
        </table>
      </div>
    </details>
  </main>
  <footer>
    <p>Rainbow bands are a visual model, not a forecast guarantee.</p>
  </footer>
</body>
</html>
"""


def write_interactive_html(fig, path: str, raw_data=None) -> None:
    plot_html = fig.to_html(
        full_html=False,
        include_plotlyjs="cdn",
        post_script=interactive_plot_post_script(),
        config={"scrollZoom": True, "displayModeBar": True, "displaylogo": False, "responsive": True},
        default_height="100%",
        default_width="100%",
    )
    Path(path).write_text(_chart_page_html(plot_html, fig, raw_data), encoding="utf-8")


def show_interactive_fig(fig, raw_data=None) -> None:
    import tempfile
    import webbrowser

    path = Path(tempfile.gettempdir()) / "bitcoin_rainbow_chart.html"
    write_interactive_html(fig, str(path), raw_data)
    webbrowser.open(path.as_uri())


def create_interactive_plot(raw_data, popt):
    """
    Build an interactive Plotly chart with hoverable band price ranges.

    Returns:
        plotly.graph_objects.Figure
    """
    extended_dates, bands = compute_bands(raw_data, popt)
    dates = pd.to_datetime(extended_dates)
    last = raw_data.loc[raw_data["Date"].idxmax()]
    last_band = band_at_price(last["Value"], bands) or ""

    fig = go.Figure()

    for i, band in enumerate(bands):
        hover_upper = [format_price(v) for v in band["upper"]]
        hover_lower = [format_price(v) for v in band["lower"]]
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=band["upper"],
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                legendgroup=band["label"],
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=band["lower"],
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor=band["color"],
                name=band["label"],
                legendgroup=band["label"],
                legendrank=i,
                showlegend=True,
                marker=dict(color=band["color"], size=10, symbol="square"),
                customdata=np.column_stack([hover_upper, hover_lower]),
                hovertemplate="<extra></extra>",
            )
        )

    date_to_idx = {d: i for i, d in enumerate(dates)}
    price_hover = []
    for _, row in raw_data.iterrows():
        idx = date_to_idx.get(pd.Timestamp(row["Date"]), -1)
        zone = band_at_price(row["Value"], bands, index=idx) if idx >= 0 else None
        zone_text = f" · {zone}" if zone else ""
        price_hover.append(
            f"BTC {format_price(row['Value'])}{zone_text}"
        )

    fig.add_trace(
        go.Scatter(
            x=raw_data["Date"],
            y=raw_data["Value"],
            mode="lines",
            name="BTC Price halo",
            showlegend=False,
            line=dict(color=PRICE_LINE_HALO, width=4.6),
            hoverinfo="skip",
        )
    )

    fig.add_trace(
        go.Scatter(
            x=raw_data["Date"],
            y=raw_data["Value"],
            mode="lines",
            name="BTC Price",
            legendrank=100,
            line=dict(color=PRICE_LINE_COLOR, width=2.4),
            marker=dict(color=PRICE_LINE_COLOR, size=9, symbol="circle"),
            hovertemplate="<extra></extra>",
            customdata=price_hover,
        )
    )

    fig.add_trace(
        go.Scatter(
            x=[last["Date"]],
            y=[last["Value"]],
            mode="markers",
            name="Latest",
            showlegend=False,
            marker=dict(
                color=PRICE_LINE_COLOR,
                size=11,
                line=dict(color=PRICE_LINE_HALO, width=2),
            ),
            hovertemplate="<extra></extra>",
        )
    )

    for halving_date in HALVING_DATES:
        fig.add_vline(
            x=halving_date,
            line=dict(color=HTML_MUTED, width=1, dash="dot"),
            opacity=0.7,
        )

    fig.update_layout(
        title=None,
        paper_bgcolor=HTML_PAPER,
        plot_bgcolor=HTML_PLOT,
        font=dict(color=HTML_TEXT, family="system-ui, -apple-system, sans-serif", size=12),
        hovermode="x",
        hoverdistance=80,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.14,
            xanchor="center",
            x=0.5,
            bgcolor="rgba(255, 253, 248, 0.94)",
            bordercolor="#d6d0c6",
            borderwidth=1,
            font=dict(size=10, color=HTML_TEXT),
            itemsizing="constant",
            itemwidth=30,
            tracegroupgap=4,
        ),
        margin=dict(l=64, r=24, t=36, b=132),
        xaxis=dict(
            showgrid=True,
            gridcolor=HTML_GRID,
            zeroline=False,
            linecolor="#d6d0c6",
            tickfont=dict(color=HTML_MUTED, size=11),
            showspikes=False,
        ),
        yaxis=dict(
            type="log",
            title=dict(text="USD (log)", font=dict(color=HTML_MUTED, size=11)),
            showgrid=True,
            gridcolor=HTML_GRID,
            zeroline=False,
            linecolor="#d6d0c6",
            tickfont=dict(color=HTML_MUTED, size=11),
            tickformat=",.0f",
            exponentformat="none",
        ),
        autosize=True,
        meta=dict(
            latest_date=last["Date"].strftime("%b %d, %Y"),
            latest_price=format_price(last["Value"]),
            latest_band=last_band,
            latest_bands=json.dumps(
                [
                    {
                        "label": band["label"],
                        "color": band["color"],
                        "lower": format_price(band["lower"][-1]),
                        "upper": format_price(band["upper"][-1]),
                    }
                    for band in bands
                ]
            ),
        ),
    )

    fig.update_xaxes(
        range=[
            raw_data["Date"].min(),
            raw_data["Date"].max() + pd.DateOffset(months=EXTEND_MONTHS),
        ]
    )
    fig.update_yaxes(range=[np.log10(0.01), None])

    return fig


def create_plot(raw_data, popt):

    # Create plot
    fig, ax = plt.subplots(figsize=FIGURE_SIZE)
    fig.patch.set_facecolor(BACKGROUND_COLOR)
    ax.set_facecolor(BACKGROUND_COLOR)

    # Plot rainbow bands and price data
    plot_rainbow(ax, raw_data, popt)
    plot_price(ax, raw_data)

    # Add halving lines
    add_halving_lines(ax)

    # Configure plot appearance
    configure_plot(ax, raw_data)

    add_legend(ax)


def add_halving_lines(ax):
    """Add vertical lines for Bitcoin halving events."""
    for halving_date in HALVING_DATES:
        ax.axvline(halving_date, color="white", linestyle="-", linewidth=1, alpha=0.5)


def extend_dates(raw_data, months=EXTEND_MONTHS):
    """
    Extend the date range of the data by a specified number of months.

    Args:
        raw_data (pd.DataFrame): Original data.
        months (int): Number of months to extend.

    Returns:
        pd.Series: Extended date range.
    """
    last_date = raw_data["Date"].max()
    extended_dates = pd.date_range(
        start=last_date + timedelta(days=1), periods=months * 30
    )
    return pd.concat([raw_data["Date"], pd.Series(extended_dates)])


def plot_rainbow(ax, raw_data, popt, num_bands=NUM_BANDS, band_width=BAND_WIDTH):
    """
    Plot rainbow bands on the given axis.

    Args:
        ax (matplotlib.axes._subplots.AxesSubplot): Axis to plot on.
        raw_data (pd.DataFrame): Raw data.
        num_bands (int): Number of bands.
        band_width (float): Width of each band.
    """
    extended_dates, bands = compute_bands(
        raw_data, popt, num_bands=num_bands, band_width=band_width
    )

    legend_handles = []
    for band in bands:
        ax.fill_between(
            extended_dates,
            band["lower"],
            band["upper"],
            alpha=1,
            color=band["color"],
            label=band["label"],
        )
        legend_handles.append(
            plt.Line2D([0], [0], color=band["color"], lw=4, label=band["label"])
        )
    return legend_handles


def plot_price(ax, raw_data):
    """
    Plot Bitcoin price data on the given axis.

    Args:
        ax (matplotlib.axes._subplots.AxesSubplot): Axis to plot on.
        raw_data (pd.DataFrame): Raw data.

    Returns:
        matplotlib.lines.Line2D: The line representing the BTC price.
    """
    line = ax.semilogy(
        raw_data["Date"].values,
        raw_data["Value"].values,
        color="white",
        label="BTC Price",
    )[0]
    last = raw_data.loc[raw_data["Date"].idxmax()]
    ax.plot(
        last["Date"],
        last["Value"],
        marker="o",
        color="white",
        markersize=9,
        markeredgecolor=BACKGROUND_COLOR,
        markeredgewidth=1.5,
        linestyle="none",
        zorder=line.get_zorder() + 1,
        clip_on=True,
    )
    return line


def y_format(y, _):
    """Custom formatter for Y-axis labels."""
    return format_price(y).replace(",", ".")


def configure_plot(ax, raw_data):
    """
    Configure the appearance of the plot.

    Args:
        ax (matplotlib.axes._subplots.AxesSubplot): Axis to configure.
        raw_data (pd.DataFrame): Raw data.
    """
    formatter = FuncFormatter(y_format)
    ax.yaxis.set_major_formatter(formatter)
    ax.set_ylim(bottom=0.01)
    ax.set_xlim(
        [
            raw_data["Date"].min(),
            raw_data["Date"].max() + pd.DateOffset(months=EXTEND_MONTHS),
        ]
    )
    ax.tick_params(axis="x", colors="white")
    ax.tick_params(axis="y", colors="white")

    # Set x-axis major ticks to every year
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    # Rotate and align the tick labels for better readability
    plt.setp(ax.get_xticklabels(), rotation=0)


def add_legend(ax):
    # Create custom legend handles with square markers, including BTC price
    legend_handles = [
        plt.Line2D(
            [0],
            [0],
            marker="s",
            color=BACKGROUND_COLOR,
            markerfacecolor="white",
            markersize=10,
            label="BTC price",
        )
    ] + [
        plt.Line2D(
            [0],
            [0],
            marker="s",
            color=BACKGROUND_COLOR,
            markerfacecolor=color,
            markersize=10,
            label=label,
        )
        for color, label in zip(
            list(COLORS_LABELS.keys()), list(COLORS_LABELS.values())
        )
    ]

    # Add legend
    legend = ax.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.15),
        ncol=len(legend_handles),
        frameon=False,
        fontsize="small",
        labelcolor="white",
    )

    # Make legend text bold
    for text in legend.get_texts():
        text.set_fontweight("bold")

    # Adjust layout to reduce empty space around the plot
    plt.subplots_adjust(left=0.05, right=0.975, top=0.875, bottom=0.1)
