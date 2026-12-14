"""Biểu đồ Plotly & thành phần HTML dùng chung — một hệ màu, một kiểu chữ, một quy ước nét.

Bảng màu theo vai trò (đã kiểm tra an toàn cho người mù màu, cả nền sáng và tối):
  - Kênh bán: màu cố định theo kênh ở mọi biểu đồ (lọc kênh không đổi màu kênh còn lại)
  - Nền tảng quảng cáo: bộ màu riêng, không trùng màu kênh bán
  - Số liệu tổng (không theo kênh): một màu trung tính
"""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go

FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'

TOKENS = {
    "light": {
        "surface": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2",
        "neutral": "#5b6b7d",
        "channel": {"Shopee": "#f47230", "TikTok Shop": "#00b894", "Lazada": "#257de0", "Website": "#f2a600"},
        "platform": {"Facebook Ads": "#6a4ce2", "Google Ads": "#008a17", "TikTok Ads": "#ee7fac"},
        "dark_label_on": {"#f2a600"},
    },
    "dark": {
        "surface": "#0e1117", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#2a2f37", "axis": "#474747",
        "neutral": "#9aa8b8",
        "channel": {"Shopee": "#e76624", "TikTok Shop": "#00a888", "Lazada": "#338ced", "Website": "#d28e05"},
        "platform": {"Facebook Ads": "#9887ef", "Google Ads": "#0aac23", "TikTok Ads": "#e24d8b"},
        "dark_label_on": set(),
    },
}

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def _base(t: dict, height: int, legend: bool = False, margin: dict | None = None) -> dict:
    m = dict(l=0, r=12, t=34 if legend else 8, b=0)
    if margin:
        m.update(margin)
    return dict(
        height=height, margin=m, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13, color=t["ink"]), separators=",.",
        hoverlabel=dict(bgcolor=t["surface"], bordercolor=t["axis"], align="left",
                        font=dict(family=FONT, size=13, color=t["ink"])),
        showlegend=legend,
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom", title_text="",
                    font=dict(size=12.5, color=t["ink2"]), itemsizing="constant"),
    )


def line_chart(wide: pd.DataFrame, colors: dict, t: dict, *, y_title: str, scale: float = 1.0,
               value_fmt: str = ",.1f", suffix: str = "", x_tickformat: str = "%d/%m",
               x_hoverformat: str = "%d/%m/%Y", y_tickformat: str = ",.0f", height: int = 360) -> go.Figure:
    """Nhiều đường theo thứ tự màu cố định; nhãn tên ở cuối đường khi các điểm cuối cách xa nhau."""
    names = [n for n in colors if n in wide.columns]
    data = wide[names] / scale
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Scatter(
            x=data.index, y=data[n], name=n, mode="lines", connectgaps=False,
            line=dict(color=colors[n], width=2),
            hovertemplate=f"{html.escape(n)}: %{{y:{value_fmt}}}{suffix}<extra></extra>"))
    ends = [(n, s.index[-1], float(s.iloc[-1])) for n in names if len(s := data[n].dropna())]
    ymax = float(np.nanmax(data.to_numpy())) if len(data) and np.isfinite(np.nanmax(data.to_numpy())) else 0
    apart = all(abs(a[2] - b[2]) >= 0.08 * ymax for i, a in enumerate(ends) for b in ends[i + 1:])
    label_ends = len(ends) > 1 and apart
    for n, x, y in ends:
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers", showlegend=False, hoverinfo="skip",
                                 marker=dict(size=9, color=colors[n], line=dict(width=2, color=t["surface"]))))
        if label_ends:
            fig.add_annotation(x=x, y=y, text=html.escape(n), showarrow=False, xanchor="left", xshift=9,
                               font=dict(size=12, color=t["ink2"]))
    fig.update_layout(**_base(t, height, legend=len(names) > 1, margin=dict(r=96 if label_ends else 16)),
                      hovermode="x unified")
    if len(data.index) > 1:   # khóa trục x: nhãn cuối đường nằm ở lề phải, không kéo giãn trục
        span = data.index[-1] - data.index[0]
        fig.update_xaxes(range=[data.index[0] - span * 0.01, data.index[-1] + span * 0.015])
        if x_hoverformat.startswith("Tuần") and len(data.index) <= 16:   # ít tuần: mỗi vạch = một tuần
            fig.update_xaxes(tick0=data.index[0], dtick=7 * 24 * 3600 * 1000)
    fig.update_xaxes(automargin=True, showgrid=False, showline=True, linecolor=t["axis"], ticks="", tickformat=x_tickformat,
                     hoverformat=x_hoverformat, tickfont=dict(size=12, color=t["ink2"]),
                     showspikes=True, spikemode="across", spikethickness=1, spikecolor=t["axis"], spikedash="solid")
    fig.update_yaxes(automargin=True, title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8), showgrid=True,
                     gridcolor=t["grid"], gridwidth=1, zeroline=False, showline=False, ticks="",
                     tickformat=y_tickformat, tickfont=dict(size=12, color=t["ink2"]), rangemode="tozero")
    return fig


def hbar(labels: list[str], values: list[float], texts: list[str], t: dict, *, color: str | None = None,
         colors: list[str] | None = None, hover: list[str] | None = None, ref: tuple[str, float, str] | None = None,
         inside: bool = False, height: int | None = None) -> go.Figure:
    """Thanh ngang, nhãn giá trị ở đầu thanh (một con số), bo 4px ở đầu dữ liệu."""
    n = len(labels)
    height = height or (36 * n + (44 if ref else 14))
    fig = go.Figure(go.Bar(
        y=labels, x=values, orientation="h", width=0.6, text=texts, cliponaxis=False,
        textposition="inside" if inside else "outside", insidetextanchor="end",
        textfont=dict(size=12.5, color="#ffffff" if inside else t["ink"]),
        marker=dict(color=colors if colors is not None else (color or t["neutral"]), cornerradius=4, line=dict(width=0)),
        hovertext=hover if hover is not None else [f"{l}: {x}" for l, x in zip(labels, texts)],
        hovertemplate="%{hovertext}<extra></extra>"))
    vmax = max([v for v in values if v is not None and np.isfinite(v)] + [ref[1] if ref else 0, 1e-9])
    fig.update_layout(**_base(t, height, margin=dict(t=30 if ref else 8, r=16)), bargap=0.3)
    fig.update_xaxes(visible=False, range=[0, vmax * 1.28], fixedrange=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", showline=True, linecolor=t["axis"],
                     tickfont=dict(size=12.5, color=t["ink"]), automargin=True, fixedrange=True, ticksuffix="  ")
    if ref:
        name, x, text = ref
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", layer="above",
                      line=dict(color=t["ink2"], width=1.5, dash="6px,4px"))
        fig.add_annotation(x=x, y=1, yref="paper", yanchor="bottom", text=f"{html.escape(name)} {text}",
                           showarrow=False, font=dict(size=12, color=t["ink2"]), xanchor="center")
    return fig


def segmented_bar(items: list[tuple[str, float, str]], t: dict, fmt_value, fmt_share) -> str:
    """Một tổng chia phần (tối đa ~6 phần): khối 28px, bo 4px, tỷ trọng in trong khối nếu đủ chỗ."""
    total = sum(v for _, v, _ in items if v and v > 0) or 1
    blocks, legend, aria = [], [], []
    for name, v, color in items:
        if not v or v <= 0:
            continue
        share = v / total
        ink = "#0b0b0b" if color in t["dark_label_on"] else "#ffffff"
        label = fmt_share(share) if share >= 0.07 else ""
        tip = html.escape(f"{name}: {fmt_value(v)} · {fmt_share(share)}")
        blocks.append(f'<div class="cd-seg" style="flex:{share:.5f} 1 0%;background:{color};color:{ink}" '
                      f'title="{tip}">{label}</div>')
        legend.append(f'<span class="cd-lg"><span class="cd-sw" style="background:{color}"></span>'
                      f'{html.escape(name)}<span class="cd-lv">{html.escape(fmt_value(v))}</span></span>')
        aria.append(tip)
    style = f"""<style>
.cd-segbar{{display:flex;gap:2px;height:28px;width:100%;margin-top:4px}}
.cd-seg{{border-radius:4px;display:flex;align-items:center;padding:0 8px;min-width:0;white-space:nowrap;
  font:600 12.5px {FONT};cursor:default}}
.cd-legend{{display:flex;flex-wrap:wrap;gap:6px 22px;margin:10px 0 4px;font:13px {FONT};color:{t['ink2']}}}
.cd-lg{{display:inline-flex;align-items:center;gap:6px}}
.cd-sw{{width:10px;height:10px;border-radius:2px;display:inline-block}}
.cd-lv{{color:{t['ink']};margin-left:4px}}
</style>"""
    return (style + f'<div class="cd-segbar" role="img" aria-label="{"; ".join(aria)}">' + "".join(blocks)
            + '</div><div class="cd-legend">' + "".join(legend) + "</div>")
