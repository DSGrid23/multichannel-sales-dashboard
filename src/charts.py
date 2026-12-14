"""Biểu đồ Plotly & thành phần HTML dùng chung — một hệ màu, một kiểu chữ, một quy ước nét.

Bảng màu theo vai trò (đã kiểm tra an toàn cho người mù màu):
  - Kênh bán: màu cố định theo kênh ở mọi biểu đồ (lọc kênh không đổi màu kênh còn lại)
  - Nền tảng quảng cáo: bộ màu riêng, không trùng màu kênh bán
  - Số liệu tổng (không theo kênh): một màu trung tính
  - Độ lớn (bản đồ, heatmap): một sắc xanh từ nhạt đến đậm
"""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go

FONT = '"Source Sans 3", "Source Sans Pro", "Source Sans", system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif'

TOKENS = {
    "light": {
        "surface": "#ffffff", "ink": "#212529", "ink2": "#6c757d", "grid": "#e9ecef", "axis": "#ced4da",
        "neutral": "#5b6b7d",
        "channel": {"Shopee": "#f47230", "TikTok Shop": "#00b894", "Lazada": "#257de0", "Website": "#f2a600"},
        "platform": {"Facebook Ads": "#6a4ce2", "Google Ads": "#008a17", "TikTok Ads": "#ee7fac"},
        "status": {"Đã hủy": "#dc3c3d", "Hoàn trả": "#f18a59"},
        "dark_label_on": {"#f2a600"},
    },
}
SEQ_BLUE = [[0.0, "#eef5fe"], [0.12, "#cce3fd"], [0.3, "#9dc8f7"], [0.5, "#6aabf1"], [0.7, "#338ced"],
            [0.85, "#2370cd"], [1.0, "#0e3d7e"]]

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}
MAP_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False, "topojsonURL": "app/static/"}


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
                    font=dict(size=12.5, color=t["ink2"]), itemsizing="constant", traceorder="normal"),
    )


def _label_color(color: str, t: dict) -> str:
    return "#0b0b0b" if color in t["dark_label_on"] else "#ffffff"


# ----------------------------------------------------------------------------- đường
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
    finite = data.to_numpy()[np.isfinite(data.to_numpy())] if len(data) else np.array([])
    ymax = float(finite.max()) if finite.size else 0.0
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
        if x_hoverformat.startswith("Tuần") and len(data.index) <= 16:
            fig.update_xaxes(tick0=data.index[0], dtick=7 * 24 * 3600 * 1000)
    fig.update_xaxes(automargin=True, showgrid=False, showline=True, linecolor=t["axis"], ticks="",
                     tickformat=x_tickformat, hoverformat=x_hoverformat, tickfont=dict(size=12, color=t["ink2"]),
                     showspikes=True, spikemode="across", spikethickness=1, spikecolor=t["axis"], spikedash="solid")
    fig.update_yaxes(automargin=True, title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8),
                     showgrid=True, gridcolor=t["grid"], gridwidth=1, zeroline=False, showline=False, ticks="",
                     tickformat=y_tickformat, tickfont=dict(size=12, color=t["ink2"]), rangemode="tozero")
    return fig


# ----------------------------------------------------------------------------- thanh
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


def share_columns(share: pd.DataFrame, colors: dict, t: dict, *, x_tickformat: str = "%m/%Y",
                  x_hoverformat: str = "Tháng %m/%Y", height: int = 340) -> go.Figure:
    """Cột chồng 100% theo thời gian (tỷ trọng từng nhóm trong tổng)."""
    names = [n for n in colors if n in share.columns]
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Bar(x=share.index, y=share[n] * 100, name=n,
                             marker=dict(color=colors[n], line=dict(width=1.5, color=t["surface"])),
                             hovertemplate=f"{html.escape(n)}: %{{y:.1f}}%<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True), barmode="stack", bargap=0.42, hovermode="x unified")
    fig.update_xaxes(showgrid=False, showline=True, linecolor=t["axis"], ticks="", tickformat=x_tickformat,
                     hoverformat=x_hoverformat, tickfont=dict(size=12, color=t["ink2"]), automargin=True)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor=t["grid"], zeroline=False,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True, fixedrange=True)
    return fig


def share_hbars(share: pd.DataFrame, colors: dict, t: dict, *, height: int | None = None) -> go.Figure:
    """Thanh ngang chồng 100%: mỗi hàng là một nhóm, mỗi đoạn là một thành phần."""
    names = [n for n in colors if n in share.columns]
    height = height or (46 * len(share) + 60)
    fig = go.Figure()
    for n in names:
        vals = share[n] * 100
        fig.add_trace(go.Bar(
            y=share.index, x=vals, name=n, orientation="h", width=0.58,
            marker=dict(color=colors[n], line=dict(width=1.5, color=t["surface"])),
            text=[f"{v:.0f}%" if v >= 8 else "" for v in vals], textposition="inside", insidetextanchor="middle",
            textfont=dict(size=12, color=_label_color(colors[n], t)),
            hovertemplate=f"%{{y}} · {html.escape(n)}: %{{x:.1f}}%<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True), barmode="stack", bargap=0.35)
    fig.update_xaxes(range=[0, 100], visible=False, fixedrange=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(size=12.5, color=t["ink"]),
                     automargin=True, fixedrange=True, ticksuffix="  ")
    return fig


def stacked_hbars(df: pd.DataFrame, colors: dict, t: dict, *, value_suffix: str = "%", scale: float = 100,
                  height: int | None = None) -> go.Figure:
    """Thanh ngang chồng theo giá trị tuyệt đối (vd. tỷ lệ hủy + tỷ lệ hoàn của từng kênh)."""
    names = [n for n in colors if n in df.columns]
    height = height or (42 * len(df) + 60)
    total = df[names].sum(axis=1) * scale
    fig = go.Figure()
    for i, n in enumerate(names):
        vals = df[n] * scale
        last = i == len(names) - 1
        fig.add_trace(go.Bar(
            y=df.index, x=vals, name=n, orientation="h", width=0.56,
            marker=dict(color=colors[n], line=dict(width=1.5, color=t["surface"])),
            text=[f"{v:.1f}{value_suffix}".replace(".", ",") for v in total] if last else None,
            textposition="outside" if last else "none", cliponaxis=False,
            textfont=dict(size=12.5, color=t["ink"]),
            hovertemplate=f"%{{y}} · {html.escape(n)}: %{{x:.1f}}{value_suffix}<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True, margin=dict(r=40)), barmode="stack", bargap=0.35)
    fig.update_xaxes(visible=False, range=[0, float(total.max() or 1) * 1.25], fixedrange=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", showline=True, linecolor=t["axis"],
                     tickfont=dict(size=12.5, color=t["ink"]), automargin=True, fixedrange=True, ticksuffix="  ")
    return fig


# ----------------------------------------------------------------------------- heatmap & bản đồ
def heatmap(z: pd.DataFrame, t: dict, *, text: pd.DataFrame | None = None, hover: str = "%{y} · %{x}: %{z}",
            colorbar_title: str = "", height: int = 320, show_scale: bool = True) -> go.Figure:
    fig = go.Figure(go.Heatmap(
        z=z.to_numpy(), x=[str(c) for c in z.columns], y=[str(i) for i in z.index], colorscale=SEQ_BLUE,
        xgap=2, ygap=2, zmin=0, text=None if text is None else text.to_numpy(),
        texttemplate=None if text is None else "%{text}", textfont=dict(size=12),
        hovertemplate=hover + "<extra></extra>", showscale=show_scale,
        colorbar=dict(title=dict(text=colorbar_title, side="top", font=dict(size=11, color=t["ink2"])),
                      thickness=10, outlinewidth=0, tickfont=dict(size=11, color=t["ink2"]), len=0.9)))
    fig.update_layout(**_base(t, height, margin=dict(r=8)))
    fig.update_xaxes(showgrid=False, ticks="", tickfont=dict(size=12, color=t["ink2"]), side="bottom", fixedrange=True,
                     automargin=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(size=12.5, color=t["ink"]),
                     fixedrange=True, automargin=True, ticksuffix=" ")
    return fig


ISLAND_LABELS = [  # (kinh độ, vĩ độ, nhãn) — thể hiện theo bản đồ hành chính Việt Nam
    (111.95, 17.85, "QĐ. Hoàng Sa (Đà Nẵng)"),
    (116.2, 12.25, "QĐ. Trường Sa<br>(Khánh Hòa)"),
    (112.4, 14.2, "Biển Đông"),
]


def island_points(geo: dict, min_lon: float = 110.5) -> list[tuple[float, float, str]]:
    """Tâm các đảo xa bờ thuộc Đà Nẵng (QĐ. Hoàng Sa) và Khánh Hòa (QĐ. Trường Sa) trong GeoJSON."""
    pts = {}
    for f in geo["features"]:
        name = f["properties"]["name"]
        if name not in ("Đà Nẵng", "Khánh Hòa"):
            continue
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        label = "Quần đảo Hoàng Sa · TP. Đà Nẵng" if name == "Đà Nẵng" else "Quần đảo Trường Sa · tỉnh Khánh Hòa"
        for poly in polys:
            ring = poly[0]
            lon = sum(c[0] for c in ring) / len(ring)
            lat = sum(c[1] for c in ring) / len(ring)
            if lon > min_lon:
                pts[(round(lon, 1), round(lat, 1))] = label
    return [(lon, lat, label) for (lon, lat), label in pts.items()]


def _money_ticks(lo: float, hi: float) -> tuple[list[float], list[str]]:
    steps = [(1, "1 tr"), (3, "3 tr"), (10, "10 tr"), (30, "30 tr"), (100, "100 tr"), (300, "300 tr"),
             (1000, "1 tỷ"), (3000, "3 tỷ"), (10000, "10 tỷ"), (30000, "30 tỷ")]
    chosen = [(v, txt) for v, txt in steps if lo <= v <= hi] or [(lo, ""), (hi, "")]
    return [float(np.log10(v)) for v, _ in chosen], [txt for _, txt in chosen]


def vn_map(geo: dict, values: pd.Series, hover: dict, t: dict, *, selected: list[str] | None = None,
           height: int = 560) -> go.Figure:
    """Bản đồ 34 tỉnh/thành: tô màu theo doanh thu (thang log, triệu ₫), bấm vào tỉnh để chọn (on_select)."""
    names = [f["properties"]["name"] for f in geo["features"]]
    raw = values.reindex(names).fillna(0).clip(lower=0)
    positive = raw[raw > 0]
    lo = float(positive.min()) if len(positive) else 1.0
    hi = float(positive.max()) if len(positive) else 10.0
    z = np.log10(raw.where(raw > 0, lo))
    tickvals, ticktext = _money_ticks(lo, hi)
    texts = [hover.get(n, f"<b>{html.escape(n)}</b><br>Chưa có đơn") for n in names]
    sel_idx = [names.index(s) for s in (selected or []) if s in names]
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=names, featureidkey="properties.name", z=z, zmin=np.log10(lo), zmax=np.log10(hi),
        colorscale=SEQ_BLUE, marker=dict(line=dict(color="#ffffff", width=0.7)), hovertext=texts,
        hovertemplate="%{hovertext}<extra></extra>",
        selectedpoints=sel_idx or None, selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=0.4)),
        colorbar=dict(title=dict(text="Doanh thu", side="top", font=dict(size=11, color=t["ink2"])),
                      tickvals=tickvals, ticktext=ticktext, thickness=10, len=0.5, x=0.98, y=0.6,
                      outlinewidth=0, tickfont=dict(size=11, color=t["ink2"]))))
    if sel_idx:
        sel_names = [names[i] for i in sel_idx]
        fig.add_trace(go.Choropleth(
            geojson=geo, locations=sel_names, featureidkey="properties.name", z=[1] * len(sel_names),
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
            marker=dict(line=dict(color="#212529", width=2.2)), hovertext=[texts[i] for i in sel_idx],
            hovertemplate="%{hovertext}<extra></extra>"))
    isl = island_points(geo)
    if isl:
        ilon, ilat, ilab = zip(*isl)
        fig.add_trace(go.Scattergeo(lon=ilon, lat=ilat, mode="markers", showlegend=False, hovertext=ilab,
                                    hovertemplate="%{hovertext}<extra></extra>",
                                    marker=dict(size=3.5, color="#868e96", line=dict(width=0))))
    lon, lat, labels = zip(*ISLAND_LABELS)
    fig.add_trace(go.Scattergeo(lon=lon, lat=lat, text=labels, mode="text", hoverinfo="skip", showlegend=False,
                                textfont=dict(size=11, color="#868e96", family=FONT)))
    fig.update_geos(visible=False, fitbounds="locations", projection_type="mercator", bgcolor="rgba(0,0,0,0)")
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=FONT, color=t["ink"]), separators=",.", clickmode="event+select",
                      dragmode=False, hoverlabel=dict(bgcolor=t["surface"], bordercolor=t["axis"],
                                                      font=dict(family=FONT, size=13, color=t["ink"])))
    return fig


# ----------------------------------------------------------------------------- HTML
def segmented_bar(items: list[tuple[str, float, str]], t: dict, fmt_value, fmt_share) -> str:
    """Một tổng chia phần (tối đa ~6 phần): khối 28px, bo 4px, tỷ trọng in trong khối nếu đủ chỗ."""
    total = sum(v for _, v, _ in items if v and v > 0) or 1
    blocks, legend, aria = [], [], []
    for name, v, color in items:
        if not v or v <= 0:
            continue
        share = v / total
        ink = _label_color(color, t)
        label = fmt_share(share) if share >= 0.07 else ""
        tip = html.escape(f"{name}: {fmt_value(v)} · {fmt_share(share)}")
        blocks.append(f'<div class="cd-seg" style="flex:{share:.5f} 1 0%;background:{color};color:{ink}" '
                      f'title="{tip}">{label}</div>')
        legend.append(f'<span class="cd-lg"><span class="cd-sw" style="background:{color}"></span>'
                      f'{html.escape(name)}<span class="cd-lv">{html.escape(fmt_value(v))}</span></span>')
        aria.append(tip)
    style = f"""<style>
.cd-segbar{{display:flex;gap:2px;height:28px;width:100%;margin-top:6px}}
.cd-seg{{border-radius:4px;display:flex;align-items:center;padding:0 8px;min-width:0;white-space:nowrap;
  font:600 12.5px {FONT};cursor:default}}
.cd-legend{{display:flex;flex-wrap:wrap;gap:6px 22px;margin:10px 0 4px;font:13px {FONT};color:{t['ink2']}}}
.cd-lg{{display:inline-flex;align-items:center;gap:6px}}
.cd-sw{{width:10px;height:10px;border-radius:2px;display:inline-block}}
.cd-lv{{color:{t['ink']};margin-left:4px;font-weight:600}}
</style>"""
    return (style + f'<div class="cd-segbar" role="img" aria-label="{"; ".join(aria)}">' + "".join(blocks)
            + '</div><div class="cd-legend">' + "".join(legend) + "</div>")
