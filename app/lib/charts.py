"""Plotly figures with one consistent look.

Colours: categorical slots from a colour-blind-checked palette; gains/losses use an aqua-green /
red pair that passes the colour-vision-deficiency check (plain green/red does not), and up candles
are hollow while down candles are filled so direction never depends on colour alone.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
GAIN, LOSS = "#00a888", "#dc3c3d"
TEXT, TEXT2, MUTED, GRID, SURFACE = "#191919", "#666666", "#9c9c9c", "#ececec", "#ffffff"
FONT = dict(family="Inter, Segoe UI, sans-serif", size=12, color=TEXT)


def style(fig: go.Figure, height: int = 380, title: str | None = None, legend: bool = True,
          hovermode: str = "x unified") -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=40 if title else 16, b=8), font=FONT,
        title=dict(text=title, font=dict(size=14, color=TEXT), x=0, xanchor="left") if title else None,
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, hovermode=hovermode, showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, font=dict(size=11, color=TEXT2)),
        hoverlabel=dict(bgcolor="white", font=dict(color=TEXT, size=12)),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=TEXT2), zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, tickfont=dict(color=TEXT2), zeroline=False, automargin=True)
    return fig


def _padded_range(values: np.ndarray, pad: float = 0.22) -> list[float]:
    """Axis range with room on both sides for bar labels placed outside the bars."""
    finite = values[np.isfinite(values)]
    if not len(finite):
        return [-1, 1]
    lo, hi = min(finite.min(), 0.0), max(finite.max(), 0.0)
    span = (hi - lo) or 1.0
    return [lo - span * pad if lo < 0 else 0 - span * 0.02, hi + span * pad if hi > 0 else 0 + span * 0.02]


def _trading_axis(fig: go.Figure, intraday: bool = False) -> None:
    breaks = [dict(bounds=["sat", "mon"])]
    if intraday:
        breaks.append(dict(bounds=[15.5, 9.25], pattern="hour"))
    fig.update_xaxes(rangebreaks=breaks)


def price_chart(df: pd.DataFrame, overlays: dict[str, tuple[pd.Series, str]] | None = None,
                bands: tuple[pd.Series, pd.Series] | None = None, levels: list[tuple[float, str]] | None = None,
                show_volume: bool = True, show_rsi: bool = True, show_macd: bool = True,
                intraday: bool = False, height: int = 640) -> go.Figure:
    """Candles + optional moving averages, Bollinger band, horizontal levels, volume, RSI and MACD panels."""
    panels = ["price"] + (["volume"] if show_volume and df["Volume"].sum() > 0 else []) + \
             (["rsi"] if show_rsi and "rsi14" in df else []) + (["macd"] if show_macd and "hist" in df else [])
    heights = {"price": 0.55, "volume": 0.13, "rsi": 0.16, "macd": 0.16}
    rows = len(panels)
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.025,
                        row_heights=[heights[p] for p in panels])
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"], name="Price",
        increasing=dict(line=dict(color=GAIN, width=1), fillcolor=SURFACE),
        decreasing=dict(line=dict(color=LOSS, width=1), fillcolor=LOSS), showlegend=False), row=1, col=1)
    if bands is not None:
        upper, lower = bands
        fig.add_trace(go.Scatter(x=upper.index, y=upper, line=dict(color=MUTED, width=1, dash="dot"),
                                 name="Bollinger band", hoverinfo="skip"), row=1, col=1)
        fig.add_trace(go.Scatter(x=lower.index, y=lower, line=dict(color=MUTED, width=1, dash="dot"),
                                 fill="tonexty", fillcolor="rgba(156,156,156,0.08)", showlegend=False,
                                 hoverinfo="skip"), row=1, col=1)
    for name, (series, color) in (overlays or {}).items():
        fig.add_trace(go.Scatter(x=series.index, y=series, name=name, line=dict(color=color, width=2)), row=1, col=1)
    for value, label in levels or []:
        fig.add_hline(y=value, line=dict(color=MUTED, width=1, dash="dash"), row=1, col=1,
                      annotation=dict(text=label, font=dict(size=10, color=TEXT2), xanchor="left"),
                      annotation_position="right")
    r = 2
    if "volume" in panels:
        colors = np.where(df["Close"] >= df["Open"], "rgba(0,168,136,0.45)", "rgba(220,60,61,0.45)")
        fig.add_trace(go.Bar(x=df.index, y=df["Volume"], marker_color=colors, name="Volume", showlegend=False), row=r, col=1)
        fig.update_yaxes(title_text="Volume", title_font=dict(size=10, color=TEXT2), row=r, col=1)
        r += 1
    if "rsi" in panels:
        fig.add_trace(go.Scatter(x=df.index, y=df["rsi14"], name="RSI 14", line=dict(color=VIOLET, width=2),
                                 showlegend=False), row=r, col=1)
        for lvl in (30, 70):
            fig.add_hline(y=lvl, line=dict(color=MUTED, width=1, dash="dot"), row=r, col=1)
        fig.update_yaxes(title_text="RSI", range=[0, 100], tickvals=[30, 50, 70], title_font=dict(size=10, color=TEXT2), row=r, col=1)
        r += 1
    if "macd" in panels:
        fig.add_trace(go.Bar(x=df.index, y=df["hist"], name="MACD histogram", showlegend=False,
                             marker_color=np.where(df["hist"] >= 0, GAIN, LOSS)), row=r, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["macd"], name="MACD", line=dict(color=BLUE, width=1.5), showlegend=False), row=r, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df["signal"], name="Signal", line=dict(color=ORANGE, width=1.5), showlegend=False), row=r, col=1)
        fig.update_yaxes(title_text="MACD", title_font=dict(size=10, color=TEXT2), row=r, col=1)
    fig.update_layout(xaxis_rangeslider_visible=False)
    _trading_axis(fig, intraday)
    return style(fig, height=height)


def diverging_bars(labels, values, title: str | None = None, suffix: str = "%", height: int | None = None,
                   horizontal: bool = True) -> go.Figure:
    """Signed values (returns, contributions) as bars: gains aqua-green, losses red, labelled with signs."""
    values = np.asarray(values, dtype=float)
    colors = np.where(values >= 0, GAIN, LOSS)
    text = [f"{v:+.1f}{suffix}" if np.isfinite(v) else "" for v in values]
    if horizontal:
        fig = go.Figure(go.Bar(y=list(labels), x=values, orientation="h", marker_color=colors, text=text,
                               textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}: %{x:+.2f}" + suffix + "<extra></extra>"))
        fig.update_yaxes(autorange="reversed", showgrid=False, type="category")
        fig.update_xaxes(range=_padded_range(values), showgrid=True, gridcolor=GRID)
        fig.add_vline(x=0, line=dict(color=MUTED, width=1))
    else:
        fig = go.Figure(go.Bar(x=list(labels), y=values, marker_color=colors, text=text, textposition="outside",
                               cliponaxis=False, hovertemplate="%{x}: %{y:+.2f}" + suffix + "<extra></extra>"))
        fig.update_xaxes(type="category")
        fig.update_yaxes(range=_padded_range(values, 0.18))
        fig.add_hline(y=0, line=dict(color=MUTED, width=1))
    h = height or max(220, 28 * len(values) + 60)
    return style(fig, height=h, title=title, legend=False, hovermode="closest")


def heatmap(table: pd.DataFrame, title: str | None = None, suffix: str = "%", height: int | None = None) -> go.Figure:
    """Diverging heatmap (red < 0 < aqua-green) with every cell labelled."""
    z = table.to_numpy(dtype=float)
    lim = float(np.nanpercentile(np.abs(z), 95)) if np.isfinite(z).any() else 1.0
    text = [[f"{v:+.1f}" if np.isfinite(v) else "" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=list(table.columns), y=[str(i) for i in table.index], zmin=-lim, zmax=lim, zmid=0,
        colorscale=[[0, LOSS], [0.5, "#efefef"], [1, GAIN]], text=text, texttemplate="%{text}",
        textfont=dict(size=11), xgap=2, ygap=2, showscale=False,
        hovertemplate="%{y} %{x}: %{z:+.2f}" + suffix + "<extra></extra>"))
    fig.update_yaxes(autorange="reversed", type="category")
    return style(fig, height=height or 40 + 30 * len(table), title=title, legend=False, hovermode="closest")


def line(series: dict[str, tuple[pd.Series, str]], title: str | None = None, height: int = 320,
         yaxis_title: str | None = None, hline: float | None = None) -> go.Figure:
    fig = go.Figure()
    for name, (s, color) in series.items():
        fig.add_trace(go.Scatter(x=s.index, y=s, name=name, line=dict(color=color, width=2)))
    if hline is not None:
        fig.add_hline(y=hline, line=dict(color=MUTED, width=1, dash="dot"))
    if yaxis_title:
        fig.update_yaxes(title_text=yaxis_title, title_font=dict(size=11, color=TEXT2))
    return style(fig, height=height, title=title, legend=len(series) > 1)


def histogram(values, vlines: list[tuple[float, str]] | None = None, title: str | None = None,
              xaxis_title: str = "", height: int = 300, color: str = BLUE, nbins: int = 40) -> go.Figure:
    fig = go.Figure(go.Histogram(x=values, nbinsx=nbins, marker=dict(color=color, line=dict(color=SURFACE, width=1)),
                                 hovertemplate="%{x}: %{y} cases<extra></extra>"))
    for x, label in vlines or []:
        fig.add_vline(x=x, line=dict(color=TEXT2, width=1.5, dash="dash"),
                      annotation=dict(text=label, font=dict(size=10, color=TEXT2)), annotation_position="top")
    fig.update_xaxes(title_text=xaxis_title, title_font=dict(size=11, color=TEXT2))
    fig.update_yaxes(title_text="Count", title_font=dict(size=11, color=TEXT2))
    return style(fig, height=height, title=title, legend=False, hovermode="closest")


def fan_chart(history: pd.Series, fan: pd.DataFrame, future_index: pd.DatetimeIndex,
              levels: list[tuple[float, str]] | None = None, height: int = 400) -> go.Figure:
    """Recent prices, then the simulated 5-95% and 25-75% ranges and the median path."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=history.index, y=history, name="Price", line=dict(color=TEXT, width=2)))
    x = future_index
    fig.add_trace(go.Scatter(x=x, y=fan["p95"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=fan["p5"], fill="tonexty", fillcolor="rgba(37,125,224,0.12)", line=dict(width=0),
                             name="5–95% of paths", hovertemplate="5th pct: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=fan["p75"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=fan["p25"], fill="tonexty", fillcolor="rgba(37,125,224,0.28)", line=dict(width=0),
                             name="25–75% of paths", hovertemplate="25th pct: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=fan["p50"], name="Median path", line=dict(color=BLUE, width=2, dash="dash")))
    for value, label in levels or []:
        fig.add_hline(y=value, line=dict(color=MUTED, width=1, dash="dot"),
                      annotation=dict(text=label, font=dict(size=10, color=TEXT2)), annotation_position="right")
    return style(fig, height=height)


def calibration_chart(cal: pd.DataFrame, height: int = 300) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0.3, 0.8], y=[0.3, 0.8], mode="lines", name="Perfectly calibrated",
                             line=dict(color=MUTED, dash="dot", width=1)))
    fig.add_trace(go.Scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers", name="Model",
                             line=dict(color=BLUE, width=2), marker=dict(size=9, line=dict(color=SURFACE, width=2)),
                             customdata=cal["days"],
                             hovertemplate="Predicted %{x:.0%} → actually up %{y:.0%} (%{customdata} days)<extra></extra>"))
    fig.update_xaxes(title_text="Predicted chance of going up", tickformat=".0%", title_font=dict(size=11, color=TEXT2))
    fig.update_yaxes(title_text="How often it actually went up", tickformat=".0%", title_font=dict(size=11, color=TEXT2))
    return style(fig, height=height, hovermode="closest")


def payoff_chart(grid, expiry_pnl, today_pnl, spot: float, breakevens: list[float],
                 sd_range: tuple[float, float] | None = None, height: int = 420) -> go.Figure:
    fig = go.Figure()
    if sd_range:
        fig.add_vrect(x0=sd_range[0], x1=sd_range[1], fillcolor="rgba(37,125,224,0.07)", line_width=0,
                      annotation=dict(text="±1 SD expected move", font=dict(size=10, color=TEXT2)),
                      annotation_position="top left")
    fig.add_trace(go.Scatter(x=grid, y=np.where(expiry_pnl >= 0, expiry_pnl, np.nan), name="At expiry (profit)",
                             line=dict(color=GAIN, width=2.5), hovertemplate="₹%{x:,.0f}: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=grid, y=np.where(expiry_pnl < 0, expiry_pnl, np.nan), name="At expiry (loss)",
                             line=dict(color=LOSS, width=2.5), hovertemplate="₹%{x:,.0f}: ₹%{y:,.0f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=grid, y=today_pnl, name="Today (theoretical)", line=dict(color=BLUE, width=2, dash="dash"),
                             hovertemplate="₹%{x:,.0f}: ₹%{y:,.0f}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1))
    fig.add_vline(x=spot, line=dict(color=TEXT2, width=1, dash="dot"),
                  annotation=dict(text=f"Spot {spot:,.0f}", font=dict(size=10, color=TEXT2)), annotation_position="bottom right")
    for b in breakevens:
        fig.add_vline(x=b, line=dict(color=MUTED, width=1, dash="dash"),
                      annotation=dict(text=f"BE {b:,.0f}", font=dict(size=10, color=TEXT2)), annotation_position="top")
    fig.update_xaxes(title_text="Underlying price at expiry", title_font=dict(size=11, color=TEXT2))
    fig.update_yaxes(title_text="Profit / loss (₹)", title_font=dict(size=11, color=TEXT2))
    return style(fig, height=height, hovermode="x unified")


def oi_chart(chain: pd.DataFrame, spot: float, field: str = "oi", height: int = 380) -> go.Figure:
    """Call vs put open interest by strike (two series, so a legend is shown)."""
    fig = go.Figure()
    fig.add_trace(go.Bar(x=chain["strike"], y=chain.get(f"call_{field}"), name="Calls", marker_color=ORANGE,
                         hovertemplate="Strike %{x}: %{y:,.0f}<extra>Calls</extra>"))
    fig.add_trace(go.Bar(x=chain["strike"], y=chain.get(f"put_{field}"), name="Puts", marker_color=BLUE,
                         hovertemplate="Strike %{x}: %{y:,.0f}<extra>Puts</extra>"))
    fig.add_vline(x=spot, line=dict(color=TEXT2, width=1, dash="dot"),
                  annotation=dict(text=f"Spot {spot:,.0f}", font=dict(size=10, color=TEXT2)))
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.05)
    return style(fig, height=height, hovermode="x unified")
