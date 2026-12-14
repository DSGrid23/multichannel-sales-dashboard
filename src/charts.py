"""Biểu đồ Plotly & thành phần HTML dùng chung — một hệ màu, một kiểu chữ, một quy ước nét.

Bảng màu theo vai trò (đã kiểm tra an toàn cho người mù màu):
  - Kênh bán: màu cố định theo kênh ở mọi biểu đồ (lọc kênh không đổi màu kênh còn lại)
  - Nền tảng quảng cáo: bộ màu riêng, không trùng màu kênh bán
  - Số liệu tổng (không theo kênh): một màu trung tính
  - Độ lớn (bản đồ, heatmap): một sắc xanh từ nhạt đến đậm
"""
from __future__ import annotations

import html
from dataclasses import dataclass, field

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
        "dark_label_on": {"#f2a600", "#84b9f3"},
    },
}
ORDINAL_BLUE = ["#84b9f3", "#338ced", "#1757ac"]   # bậc thứ tự (nhạt → đậm), đã kiểm tra --ordinal
UP_COLOR, DOWN_COLOR, SOFT_NEUTRAL = "#1757ac", "#dc3c3d", "#a3acb6"
SEQ_BLUE = [[0.0, "#eef5fe"], [0.12, "#cce3fd"], [0.3, "#9dc8f7"], [0.5, "#6aabf1"], [0.7, "#338ced"],
            [0.85, "#2370cd"], [1.0, "#0e3d7e"]]

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}
MAP_CONFIG = {"displayModeBar": False, "responsive": True, "scrollZoom": False, "topojsonURL": "app/static/"}
COST_COLORS = {"Giá vốn": "#5b6b7d", "Phí sàn & thanh toán": "#a3acb6", "Quảng cáo": "#84b9f3"}
PROFIT_COLOR, LOSS_COLOR = "#198754", "#dc3c3d"
DIM_OPACITY = 0.28


# ----------------------------------------------------------------------------- chọn để lọc (cross-filter)
@dataclass
class Sel:
    """Biểu đồ bấm được để lọc: `selected` = các phần tử đang chọn (tô đậm, phần còn lại mờ đi),
    `token` = số phiên bản bộ lọc, gắn vào customdata để mỗi lần bộ lọc đổi biểu đồ là một widget mới."""
    selected: list = field(default_factory=list)
    token: int = 0


def _vn(v: float, digits: int = 1) -> str:
    """Số kiểu Việt Nam: 1.234,5 (dấu chấm ngăn nghìn, dấu phẩy thập phân)."""
    return f"{v:,.{digits}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _dim_list(base, n: int) -> list:
    if isinstance(base, (list, tuple, np.ndarray, pd.Series)):
        return list(base)
    return [base] * n


def _apply_sel(fig: go.Figure, members: list, sel: Sel | None, *, text_dim: str = "#adb5bd",
               dim_markers: bool = True) -> None:
    """members[i] = phần tử của từng điểm trong trace i (None = trace không bấm được).

    Làm mờ bằng mảng độ mờ từng điểm (không dùng `selectedpoints`): Streamlit tạo widget mới mỗi khi
    hình đổi, nên nếu Plotly coi điểm là "đang chọn" thì bấm lại sẽ thành bỏ chọn mà không gửi sự kiện."""
    if sel is None:
        return
    chosen = set(sel.selected)
    for tr, mem in zip(fig.data, members):
        if mem is None:
            continue
        mem = list(mem)
        tr.customdata = [[m, sel.token] for m in mem]
        if not chosen or not dim_markers:
            continue
        keep = [m in chosen for m in mem]
        base = tr.marker.opacity if tr.marker.opacity is not None else 1.0
        tr.marker.opacity = [b * (1 if k else DIM_OPACITY) for b, k in zip(_dim_list(base, len(mem)), keep)]
        # Khi marker.opacity là mảng, Plotly không tự tạo `selected`/`unselected` → bấm vào thanh có nhãn chữ
        # sẽ lỗi ("reading 'textfont'") và Streamlit không nhận được lần bấm. Khai báo sẵn để tránh.
        tr.selected = dict(marker=dict(opacity=1))
        tr.unselected = dict(marker=dict(opacity=DIM_OPACITY))
        if tr.text is not None and tr.type in ("bar", "scatter"):
            colors = _dim_list(tr.textfont.color if tr.textfont.color is not None else "#212529", len(mem))
            tr.textfont.color = [c if k else text_dim for c, k in zip(colors, keep)]
    fig.update_layout(clickmode="event+select", dragmode=False)


def _member(m):
    """Phần tử trong customdata; ô heatmap là cặp (hàng, cột). Streamlit gửi mảng lồng về dưới dạng
    {"0": hàng, "1": cột} nên chấp nhận cả list lẫn dict."""
    if isinstance(m, dict):
        return tuple(m[k] for k in sorted(m, key=lambda k: int(k) if str(k).isdigit() else 0))
    if isinstance(m, list):
        return tuple(m)
    return m


def picked_members(event) -> list | None:
    """Đọc lại phần tử vừa bấm từ sự kiện chọn của st.plotly_chart (ngược với `_apply_sel`): customdata[0] của
    từng điểm. [] = bỏ chọn; None = bấm vào điểm không gắn phần tử nào (vd. nhãn quần đảo trên bản đồ)."""
    try:
        points = list(event["selection"]["points"]) if event is not None else []
    except (KeyError, TypeError):
        return None
    out = []
    for pt in points:
        cd = pt.get("customdata") if isinstance(pt, dict) else None
        if isinstance(cd, (list, tuple)) and cd and cd[0] is not None:
            out.append(_member(cd[0]))
    if points and not out:
        return None
    return list(dict.fromkeys(out))


def toggle_pick(picked: list, current: list) -> list:
    """Bấm phần tử mới → lọc theo nó (thay lựa chọn cũ); bấm lại đúng phần tử đang lọc hoặc bỏ chọn → bỏ lọc."""
    return [] if not picked or set(picked) == set(current) else list(picked)


def _outline_cells(fig: go.Figure, cells: list[tuple[float, float]], t: dict, *, w: float = 0.5,
                   h: float = 0.5, xref: str = "x", yref: str = "y") -> None:
    """Viền đậm quanh các ô heatmap đang chọn (tọa độ tâm ô theo trục số)."""
    for x, y in cells:
        fig.add_shape(type="rect", x0=x - w, x1=x + w, y0=y - h, y1=y + h, xref=xref, yref=yref, layer="above",
                      line=dict(color=t["ink"], width=2.2), fillcolor="rgba(0,0,0,0)")


def _pick_overlay(fig: go.Figure, xs: list, ys: list, custom: list, hover: list[str]) -> None:
    """Lớp điểm vô hình phủ lên heatmap để bấm chọn được ô (heatmap của Plotly không hỗ trợ chọn)."""
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="markers", showlegend=False, customdata=custom, hovertext=hover,
        hovertemplate="%{hovertext}<extra></extra>",
        marker=dict(size=14, symbol="square", opacity=0, color="#000000")))
    fig.update_layout(clickmode="event+select", dragmode=False, hovermode="closest", hoverdistance=-1)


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
         inside: bool = False, height: int | None = None, headroom: float = 1.28, sel: Sel | None = None,
         members: list | None = None) -> go.Figure:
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
    fig.update_xaxes(visible=False, range=[0, vmax * headroom], fixedrange=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", showline=True, linecolor=t["axis"],
                     tickfont=dict(size=12.5, color=t["ink"]), automargin=True, fixedrange=True, ticksuffix="  ")
    if ref:
        name, x, text = ref
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", layer="above",
                      line=dict(color=t["ink2"], width=1.5, dash="6px,4px"))
        fig.add_annotation(x=x, y=1, yref="paper", yanchor="bottom", text=f"{html.escape(name)} {text}",
                           showarrow=False, font=dict(size=12, color=t["ink2"]), xanchor="center")
    _apply_sel(fig, [members or labels], sel, text_dim=t["ink2"] if inside else "#adb5bd")
    return fig


def share_columns(share: pd.DataFrame, colors: dict, t: dict, *, x_tickformat: str = "%m/%Y",
                  x_hoverformat: str = "Tháng %m/%Y", height: int = 340, sel: Sel | None = None) -> go.Figure:
    """Cột chồng 100% theo thời gian (tỷ trọng từng nhóm trong tổng)."""
    names = [n for n in colors if n in share.columns]
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Bar(x=share.index, y=share[n] * 100, name=n,
                             marker=dict(color=colors[n], line=dict(width=1.5, color=t["surface"])),
                             hovertemplate=(f"%{{x}} · {html.escape(n)}: %{{y:.1f}}%<extra></extra>" if sel else
                                            f"{html.escape(n)}: %{{y:.1f}}%<extra></extra>")))
    fig.update_layout(**_base(t, height, legend=True), barmode="stack", bargap=0.42,
                      hovermode="closest" if sel else "x unified")
    fig.update_xaxes(showgrid=False, showline=True, linecolor=t["axis"], ticks="", tickformat=x_tickformat,
                     hoverformat=x_hoverformat, tickfont=dict(size=12, color=t["ink2"]), automargin=True)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor=t["grid"], zeroline=False,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True, fixedrange=True)
    fig.update_xaxes(fixedrange=True)
    _apply_sel(fig, [[n] * len(share) for n in names], sel)
    return fig


def share_hbars(share: pd.DataFrame, colors: dict, t: dict, *, height: int | None = None,
                sel: Sel | None = None) -> go.Figure:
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
    _apply_sel(fig, [list(share.index)] * len(names), sel, text_dim=t["ink2"])
    return fig


def stacked_hbars(df: pd.DataFrame, colors: dict, t: dict, *, value_suffix: str = "%", scale: float = 100,
                  height: int | None = None, sel: Sel | None = None) -> go.Figure:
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
            text=[f"{_vn(v)}{value_suffix}" for v in total] if last else None,
            textposition="outside" if last else "none", cliponaxis=False,
            textfont=dict(size=12.5, color=t["ink"]),
            hovertemplate=f"%{{y}} · {html.escape(n)}: %{{x:.1f}}{value_suffix}<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True, margin=dict(r=40)), barmode="stack", bargap=0.35)
    fig.update_xaxes(visible=False, range=[0, float(total.max() or 1) * 1.25], fixedrange=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", showline=True, linecolor=t["axis"],
                     tickfont=dict(size=12.5, color=t["ink"]), automargin=True, fixedrange=True, ticksuffix="  ")
    _apply_sel(fig, [list(df.index)] * len(names), sel)
    return fig


# ----------------------------------------------------------------------------- heatmap & bản đồ
def heatmap(z: pd.DataFrame, t: dict, *, text: pd.DataFrame | None = None, hover: str = "%{y} · %{x}: %{z}",
            colorbar_title: str = "", height: int = 320, show_scale: bool = True, sel: Sel | None = None,
            cell_hover: list[list[str]] | None = None, sel_rows: list | None = None,
            sel_cols: list | None = None) -> go.Figure:
    """Heatmap; với `sel` thì bấm vào ô để lọc theo cả hàng lẫn cột (vd. danh mục × kênh), ô ngoài lựa chọn mờ đi."""
    xs, ys = [str(c) for c in z.columns], [str(i) for i in z.index]
    fig = go.Figure(go.Heatmap(
        z=z.to_numpy(), x=xs, y=ys, colorscale=SEQ_BLUE,
        xgap=2, ygap=2, zmin=0, text=None if text is None else text.to_numpy(),
        texttemplate=None if text is None else "%{text}", textfont=dict(size=12),
        hovertemplate=None if sel else hover + "<extra></extra>", hoverinfo="skip" if sel else None,
        showscale=show_scale,
        colorbar=dict(title=dict(text=colorbar_title, side="top", font=dict(size=11, color=t["ink2"])),
                      thickness=10, outlinewidth=0, tickfont=dict(size=11, color=t["ink2"]), len=0.9)))
    fig.update_layout(**_base(t, height, margin=dict(r=8)))
    if sel is not None:
        rows, cols = set(sel_rows or []), set(sel_cols or [])
        if rows or cols:
            mask = np.array([[(not rows or r in rows) and (not cols or c in cols) for c in z.columns] for r in z.index])
            veil = "rgba(255,255,255,0.72)"
            fig.add_trace(go.Heatmap(z=np.where(mask, np.nan, 1.0), x=xs, y=ys, xgap=2, ygap=2, zmin=0, zmax=1,
                                     colorscale=[[0, veil], [1, veil]], showscale=False, hoverinfo="skip"))
        cells = [(i, j) for i in range(len(ys)) for j in range(len(xs))]
        _pick_overlay(fig, [xs[j] for i, j in cells], [ys[i] for i, j in cells],
                      [[[str(z.index[i]), str(z.columns[j])], sel.token] for i, j in cells],
                      [cell_hover[i][j] if cell_hover else "" for i, j in cells])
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


def vn_map(geo: dict, values: pd.Series, hover: dict, t: dict, *, sel: Sel | None = None,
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
    sel_idx = [names.index(s) for s in (sel.selected if sel else []) if s in names]
    opacity = [1.0 if (not sel_idx or i in sel_idx) else 0.4 for i in range(len(names))]
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=names, featureidkey="properties.name", z=z, zmin=np.log10(lo), zmax=np.log10(hi),
        colorscale=SEQ_BLUE, marker=dict(line=dict(color="#ffffff", width=0.7), opacity=opacity), hovertext=texts,
        hovertemplate="%{hovertext}<extra></extra>",
        customdata=[[n, sel.token] for n in names] if sel else None,
        colorbar=dict(title=dict(text="Doanh thu", side="top", font=dict(size=11, color=t["ink2"])),
                      tickvals=tickvals, ticktext=ticktext, thickness=10, len=0.5, x=0.98, y=0.6,
                      outlinewidth=0, tickfont=dict(size=11, color=t["ink2"]))))
    if sel_idx:
        sel_names = [names[i] for i in sel_idx]
        fig.add_trace(go.Choropleth(
            geojson=geo, locations=sel_names, featureidkey="properties.name", z=[1] * len(sel_names),
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
            marker=dict(line=dict(color="#212529", width=2.2)), hoverinfo="skip"))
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


# ----------------------------------------------------------------------------- biểu đồ bổ sung
def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


def _ref_line(fig: go.Figure, t: dict, *, x=None, y=None, label: str = "", label_side: str = "right",
              label_at: float | None = None, below: bool = False) -> None:
    """Đường tham chiếu 1,5px nét đứt màu chữ phụ, kèm tên + số ở cuối đường.
    Đường ngang: label_at = tọa độ x (theo dữ liệu) của mép phải nhãn khi cần né dữ liệu; below = nhãn dưới đường."""
    line = dict(color=t["ink2"], width=1.5, dash="6px,4px")
    font = dict(size=12, color=t["ink2"])
    if x is not None:
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=1, yref="paper", layer="above", line=line)
        if label:
            fig.add_annotation(x=x, y=1, yref="paper", yanchor="bottom", xanchor="center", text=label,
                               showarrow=False, font=font)
    else:
        fig.add_shape(type="line", x0=0, x1=1, xref="paper", y0=y, y1=y, layer="below", line=line)
        if label and label_at is not None:
            fig.add_annotation(x=label_at, xref="x", y=y, xanchor="right", yanchor="top" if below else "bottom",
                               text=label, showarrow=False, font=font)
        elif label:
            left = label_side == "left"
            fig.add_annotation(x=0.01 if left else 1, xref="paper", y=y, xanchor="left" if left else "right",
                               yanchor="bottom", text=label, showarrow=False, font=font)


WEEKDAY_SHORT = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def calendar_heatmap(daily: pd.DataFrame, t: dict, *, hover: list[str], value_col: str = "rev",
                     scale: float = 1e6, height: int = 206, sel: Sel | None = None) -> tuple[go.Figure, int]:
    """Lịch nhiệt: mỗi cột một tuần (thứ Hai đầu tuần), mỗi hàng một thứ, màu = doanh thu ngày.
    Với `sel`: bấm vào một ngày để chọn (thành viên = 'YYYY-MM-DD'), ngày đang chọn có viền đậm."""
    idx = pd.DatetimeIndex(daily.index)
    wk = idx - pd.to_timedelta(idx.weekday, unit="D")
    weeks = list(pd.DatetimeIndex(wk.unique()).sort_values())
    col = {w: i for i, w in enumerate(weeks)}
    z = np.full((7, len(weeks)), np.nan)
    text = np.full((7, len(weeks)), "", dtype=object)
    vals = daily[value_col].to_numpy(dtype=float) / scale
    for k, (day, w) in enumerate(zip(idx, wk)):
        z[day.weekday(), col[w]] = vals[k]
        text[day.weekday(), col[w]] = hover[k]
    ticks, labels = [], []
    for m in pd.date_range(idx[0].replace(day=1), idx[-1], freq="MS"):
        first = max(m, idx[0])
        w = first - pd.Timedelta(days=first.weekday())
        if w in col and (not ticks or col[w] - ticks[-1] >= 3):
            ticks.append(col[w])
            labels.append(f"Thg {m.month}")
    fig = go.Figure(go.Heatmap(
        z=z, x=list(range(len(weeks))), y=WEEKDAY_SHORT, colorscale=SEQ_BLUE, zmin=0, xgap=3, ygap=3,
        hoverongaps=False, hovertext=text, hovertemplate="%{hovertext}<extra></extra>",
        colorbar=dict(title=dict(text="tr ₫", side="top", font=dict(size=11, color=t["ink2"])), thickness=10,
                      len=1.0, outlinewidth=0, tickfont=dict(size=11, color=t["ink2"]))))
    fig.update_layout(**_base(t, height, margin=dict(t=26, r=8)))
    fig.update_xaxes(tickvals=ticks, ticktext=labels, side="top", showgrid=False, zeroline=False, ticks="",
                     fixedrange=True, range=[-0.6, len(weeks) - 0.4], tickfont=dict(size=12, color=t["ink2"]),
                     automargin=True, ticklabeloverflow="allow")
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False, ticks="", fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), ticksuffix=" ", automargin=True)
    if sel is not None:
        fig.data[0].hovertemplate, fig.data[0].hoverinfo = None, "skip"
        members = [d.strftime("%Y-%m-%d") for d in idx]
        _pick_overlay(fig, [col[w] for w in wk], [WEEKDAY_SHORT[d.weekday()] for d in idx],
                      [[m, sel.token] for m in members], hover)
        chosen = set(sel.selected)
        _outline_cells(fig, [(col[w], d.weekday()) for d, w, m in zip(idx, wk, members) if m in chosen], t)
    return fig, len(weeks)


def waterfall_h(steps: list[tuple[str, float, str, str]], t: dict, *, texts: list[str],
                hover: list[str]) -> go.Figure:
    """Thác nước ngang: steps = (nhãn, giá trị, 'total' | 'minus', màu). Đoạn nối 1px giữa các bước."""
    labels, bases, lengths, colors, levels = [], [], [], [], []
    level = 0.0
    for label, value, kind, color in steps:
        if kind == "total":
            bases.append(0.0)
            level = value
        else:
            level -= value
            bases.append(level)
        lengths.append(value)
        labels.append(label)
        colors.append(color)
        levels.append(level)
    n = len(steps)
    # Tổng âm (vd. lỗ sau quảng cáo): thanh đi sang trái, nhãn đặt bên phải mốc 0 để không đè lên tên dòng
    neg_total = [kind == "total" and value < 0 for _, value, kind, _ in steps]
    fig = go.Figure(go.Bar(
        y=labels, x=lengths, base=bases, orientation="h", width=0.56,
        text=["" if neg else txt for txt, neg in zip(texts, neg_total)], textposition="outside",
        cliponaxis=False, textfont=dict(size=12.5, color=t["ink"]),
        marker=dict(color=colors, cornerradius=4, line=dict(width=0)),
        hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"))
    for i in range(n - 1):
        fig.add_shape(type="line", x0=levels[i], x1=levels[i], y0=i + 0.28, y1=i + 0.72, xref="x", yref="y",
                      line=dict(color=t["axis"], width=1))
    for label, txt, neg in zip(labels, texts, neg_total):
        if neg:
            fig.add_annotation(x=0, y=label, xref="x", yref="y", xanchor="left", xshift=6, text=txt, showarrow=False,
                               font=dict(size=12.5, color=t["ink"]))
    top = max([b + v for b, v in zip(bases, lengths)] + [0.0]) or 1.0
    low = min([0.0] + bases + [b + v for b, v in zip(bases, lengths)])   # lỗ: thanh đi về bên trái mốc 0
    span = top - low
    fig.update_layout(**_base(t, 40 * n + 16, margin=dict(r=16)), bargap=0.3)
    fig.update_xaxes(visible=False, range=[low - span * 0.24 if low < 0 else 0, top + span * 0.24], fixedrange=True)
    if low < 0:
        fig.add_shape(type="line", x0=0, x1=0, y0=0, y1=1, yref="paper", line=dict(color=t["axis"], width=1))
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", showline=True, linecolor=t["axis"],
                     tickfont=dict(size=12.5, color=t["ink"]), automargin=True, fixedrange=True, ticksuffix="  ")
    return fig


def diverging_columns(labels: list[str], values: list[float], t: dict, *, texts: list[str], hover: list[str],
                      pos_color: str = UP_COLOR, neg_color: str = DOWN_COLOR, height: int = 300) -> go.Figure:
    """Cột tăng/giảm quanh mốc 0 (đơn vị %): tăng một màu, giảm một màu, nhãn chọn lọc."""
    vals = [v * 100 for v in values]
    fig = go.Figure(go.Bar(
        x=labels, y=vals, width=0.5, text=texts, textposition="outside", cliponaxis=False, constraintext="none",
        textfont=dict(size=12.5, color=t["ink"]),
        marker=dict(color=[pos_color if v >= 0 else neg_color for v in vals], cornerradius=4, line=dict(width=0)),
        hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"))
    lo, hi = min(0.0, min(vals)), max(0.0, max(vals))
    pad = (hi - lo) * 0.16 or 1.0
    fig.update_layout(**_base(t, height, margin=dict(t=14, r=8)))
    fig.update_xaxes(type="category", showgrid=False, showline=False, ticks="", fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True)
    fig.update_yaxes(range=[lo - pad, hi + pad], ticksuffix="%", tickformat=",.0f", showgrid=True, gridcolor=t["grid"],
                     zeroline=True, zerolinecolor=t["axis"], zerolinewidth=1, fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True)
    return fig


def box_h(stats: pd.DataFrame, colors: dict, t: dict, *, hover: list[str], scale: float = 1e3,
          ref: tuple[str, float] | None = None, x_title: str = "", sel: Sel | None = None) -> go.Figure:
    """Hộp ngang tính sẵn: râu 5%–95%, hộp 25%–75%, vạch trung vị, ◆ trung bình. Màu theo kênh."""
    names = [n for n in colors if n in stats.index]
    st_ = stats.loc[names] / scale
    chosen = set(sel.selected) if sel else set()
    on = {n: not chosen or n in chosen for n in names}
    fig = go.Figure()
    for n in names:
        r = st_.loc[n]
        fig.add_trace(go.Box(
            y=[n], q1=[r["q1"]], median=[r["median"]], q3=[r["q3"]], lowerfence=[r["p05"]], upperfence=[r["p95"]],
            orientation="h", name=n, width=0.46, whiskerwidth=0.5, fillcolor=_rgba(colors[n], 0.16 if on[n] else 0.05),
            line=dict(color=colors[n] if on[n] else _rgba(colors[n], 0.3), width=2), hoverinfo="skip",
            showlegend=False))
    fig.add_trace(go.Scatter(
        y=names, x=st_["mean"], mode="markers", hoverinfo="skip", showlegend=False,
        marker=dict(symbol="diamond", size=11, color=[colors[n] for n in names], line=dict(width=2, color=t["surface"]),
                    opacity=[1 if on[n] else DIM_OPACITY for n in names])))
    fig.add_trace(go.Bar(
        y=names, x=(st_["p95"] - st_["p05"]).tolist(), base=st_["p05"].tolist(), orientation="h", width=0.7,
        marker=dict(color="rgba(0,0,0,0)"), hovertext=hover, hovertemplate="%{hovertext}<extra></extra>",
        showlegend=False))
    if ref:
        _ref_line(fig, t, x=ref[1] / scale, label=ref[0])
    fig.update_layout(**_base(t, 58 * len(names) + (64 if ref else 40), margin=dict(t=30 if ref else 8, r=16)))
    fig.update_xaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, ticks="", tickformat=",.0f", fixedrange=True,
                     rangemode="tozero", tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text=x_title, font=dict(size=12, color=t["ink2"]), standoff=6))
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(size=12.5, color=t["ink"]),
                     automargin=True, fixedrange=True, ticksuffix="  ")
    _apply_sel(fig, [None] * (len(names) + 1) + [names], sel)
    return fig


def hour_profile(wide: pd.DataFrame, colors: dict, t: dict, *, height: int = 330) -> go.Figure:
    """Tỷ trọng đơn theo giờ trong ngày, mỗi kênh một đường (cộng lại 100% trong từng kênh)."""
    names = [n for n in colors if n in wide.columns]
    x = [f"{h}h" for h in wide.index]
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Scatter(x=x, y=wide[n], name=n, mode="lines", line=dict(color=colors[n], width=2),
                                 hovertemplate=f"{html.escape(n)}: %{{y:.1f}}%<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=len(names) > 1), hovermode="x unified")
    fig.update_xaxes(type="category", tickvals=[f"{h}h" for h in range(0, 24, 3)], showgrid=False, showline=True,
                     linecolor=t["axis"], ticks="", tickfont=dict(size=12, color=t["ink2"]), fixedrange=True,
                     automargin=True,
                     showspikes=True, spikemode="across", spikethickness=1, spikecolor=t["axis"], spikedash="solid")
    fig.update_yaxes(ticksuffix="%", tickformat=",.0f", rangemode="tozero", showgrid=True, gridcolor=t["grid"],
                     zeroline=False, ticks="", tickfont=dict(size=12, color=t["ink2"]), fixedrange=True,
                     automargin=True, title=dict(text="% số đơn của kênh", font=dict(size=12, color=t["ink2"]), standoff=8))
    return fig


def concentration_curve(df: pd.DataFrame, t: dict, *, class_colors: dict, class_names: dict, hover: list[str],
                        height: int = 340, sel: Sel | None = None, member_col: str = "name") -> go.Figure:
    """Đường Pareto: % số mặt hàng (xếp theo doanh thu giảm dần) → % doanh thu cộng dồn, điểm tô theo nhóm ABC."""
    fig = go.Figure()
    fig.add_shape(type="line", x0=0, y0=0, x1=100, y1=100, layer="below",
                  line=dict(color=t["axis"], width=1.5, dash="6px,4px"))
    fig.add_annotation(x=74, y=58, text="Nếu chia đều", showarrow=False, textangle=0,
                       font=dict(size=12, color=t["ink2"]))
    _ref_line(fig, t, y=80, label="80% doanh thu", label_side="left")
    xs = [0.0] + (df["pct_items"] * 100).tolist()
    ys = [0.0] + (df["cum"] * 100).tolist()
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=t["neutral"], width=2), fill="tozeroy",
                             fillcolor=_rgba(t["neutral"], 0.08), hoverinfo="skip", showlegend=False))
    hv = pd.Series(hover, index=df.index)
    members = [None]
    for cls in ("A", "B", "C"):
        sub = df[df["abc"] == cls]
        if sub.empty:
            continue
        members.append(sub[member_col].tolist())
        fig.add_trace(go.Scatter(
            x=sub["pct_items"] * 100, y=sub["cum"] * 100, mode="markers", name=class_names[cls],
            marker=dict(size=10, color=class_colors[cls], line=dict(width=2, color=t["surface"])),
            hovertext=hv.loc[sub.index].tolist(), hovertemplate="%{hovertext}<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True))
    fig.update_xaxes(range=[0, 101], ticksuffix="%", tickformat=",.0f", showgrid=True, gridcolor=t["grid"],
                     zeroline=False, showline=True, linecolor=t["axis"], ticks="", fixedrange=True, automargin=True,
                     tickfont=dict(size=12, color=t["ink2"]),
                     title=dict(text="% số mặt hàng (bán chạy nhất trước)", font=dict(size=12, color=t["ink2"]), standoff=6))
    fig.update_yaxes(range=[0, 104], ticksuffix="%", tickformat=",.0f", showgrid=True, gridcolor=t["grid"],
                     zeroline=False, ticks="", fixedrange=True, tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text="% doanh thu cộng dồn", font=dict(size=12, color=t["ink2"]), standoff=8))
    _apply_sel(fig, members, sel)
    return fig


_LABEL_POS = [("top center", 0), ("bottom center", 1), ("middle right", 2), ("middle left", 2),   # sát bóng trước,
              ("top right", 4), ("top left", 4), ("bottom right", 5), ("bottom left", 5)]       # chéo góc sau cùng


def _text_width(text: str, font: float = 11.5) -> float:
    return len(text) * font * 0.52 + 4


def _circle_box(cx: float, cy: float, r: float) -> tuple:
    return cx - r, cy - r, cx + r, cy + r


def _overlap(a: tuple, b: tuple) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _label_box(cx: float, cy: float, r: float, w: float, h: float, pos: str) -> tuple:
    """Khung chữ theo cách Plotly đặt textposition cạnh marker (lệch 1,25 × bán kính + 1px)."""
    v, hz = pos.split()
    off = 1.25 * r + 1
    bx = cx - w / 2 if hz == "center" else (cx + off if hz == "right" else cx - off - w)
    by = cy + off if v == "top" else (cy - off - h if v == "bottom" else cy - h / 2)
    return bx, by, bx + w, by + h


def _place_labels(points: dict, labels: dict, order: list, plot_w: float, plot_h: float, *,
                  font: float = 11.5) -> tuple[dict, list]:
    """Chọn textposition cho từng nhãn: tránh đè lên bóng khác, nhãn đã đặt và mép vùng vẽ.
    points: i → (cx, cy, r) theo pixel ước lượng, gốc ở góc dưới trái vùng vẽ. Trả về (vị trí, khung các nhãn)."""
    circles = {i: _circle_box(*c) for i, c in points.items()}
    placed = []
    frame = (-8, -8, plot_w + 14, plot_h + 6)
    out = {}
    for i in order:
        cx, cy, r = points[i]
        w, h = _text_width(labels[i], font), font * 1.25
        best = None
        for pos, pref in _LABEL_POS:
            box = _label_box(cx, cy, r, w, h, pos)
            area = (box[2] - box[0]) * (box[3] - box[1])
            cost = (pref * 40 + sum(_overlap(box, c) for j, c in circles.items() if j != i)
                    + 2 * sum(_overlap(box, b) for b in placed) + 3 * (area - _overlap(box, frame)))
            if best is None or cost < best[0]:
                best = (cost, pos, box)
        out[i] = best[1]
        placed.append(best[2])
    return out, placed


def bubble(df: pd.DataFrame, t: dict, *, x: str, y: str, size: str, hover: list[str], x_title: str, y_title: str,
           group: str | None = None, colors: dict | None = None, label_col: str | None = None,
           label_rows=None, ref: tuple[str, float] | None = None, x_tickformat: str = ",.0f",
           y_tickformat: str = ",.0f", y_suffix: str = "", height: int = 380, max_px: float = 44,
           sel: Sel | None = None, member_col: str | None = None, x_suffix: str = "",
           y_floor: float | None = 0.0, plot_width: float = 480) -> go.Figure:
    """Biểu đồ bóng: vị trí theo x/y, diện tích bóng theo `size`; nhãn tên chỉ cho vài điểm chọn lọc.
    Với `sel` + `member_col`: bấm vào bóng để lọc, bóng đang chọn luôn có nhãn tên.
    Nhãn tên và nhãn đường tham chiếu được đặt ở chỗ ít đè lên bóng nhất (ước lượng theo `plot_width` px)."""
    s = df[size].clip(lower=0).astype(float)
    px = 10 + np.sqrt(s / (s.max() or 1)) * (max_px - 10)
    hv = pd.Series(hover, index=df.index)
    keep = set(label_rows) if label_rows is not None else set()
    chosen = set()
    if sel is not None and member_col and sel.selected:
        chosen = set(df.index[df[member_col].isin(sel.selected)])
        keep |= chosen
    xr = (df[x].max() - df[x].min()) or 1.0
    x0, x1 = df[x].min() - xr * 0.12, df[x].max() + xr * 0.12
    ylo, yhi = min(df[y].min(), ref[1] if ref else df[y].min()), max(df[y].max(), ref[1] if ref else df[y].max())
    ypad = (yhi - ylo) * 0.22 or 1.0
    y0, y1 = (ylo - ypad if y_floor is None else max(y_floor, ylo - ypad)), yhi + ypad
    plot_h = height - (34 if group is not None else 8) - 52
    pts = {i: ((df.at[i, x] - x0) / (x1 - x0) * plot_width, (df.at[i, y] - y0) / (y1 - y0) * plot_h, px.at[i] / 2)
           for i in df.index}
    order = sorted(keep, key=lambda i: (i not in chosen, -s.at[i]))
    pos, label_boxes = (_place_labels(pts, {i: str(df.at[i, label_col]) for i in keep}, order, plot_width, plot_h)
                        if label_col else ({}, []))
    ref_at = ref_below = None
    if ref:   # nhãn đường tham chiếu: chỗ trống gần đầu phải nhất (trên hoặc dưới đường), sau khi đã đặt nhãn bóng
        ry, w = (ref[1] - y0) / (y1 - y0) * plot_h, _text_width(ref[0])
        avoid = [_circle_box(*c) for c in pts.values()] + [b for b in label_boxes]
        best = None
        for right in np.arange(plot_width, w + 3, -12.0):
            for below in (False, True):
                box = (right - w, ry - 16, right, ry - 1) if below else (right - w, ry + 1, right, ry + 16)
                cost = sum(_overlap(box, a) for a in avoid) + (plot_width - right) * 0.6 + (25 if below else 0)
                if best is None or cost < best[0]:
                    best = (cost, right, below)
        _, right, ref_below = best
        ref_at = x0 + right / plot_width * (x1 - x0)
    groups = [(None, df.index)] if group is None else [(g, df.index[df[group] == g]) for g in colors if (df[group] == g).any()]
    fig = go.Figure()
    members = []
    for g, idx in groups:
        sub = df.loc[idx]
        members.append(sub[member_col].tolist() if member_col else None)
        color = t["neutral"] if g is None else colors[g]
        texts = [str(sub.at[i, label_col]) if (label_col and i in keep) else "" for i in idx]
        fig.add_trace(go.Scatter(
            x=sub[x], y=sub[y], mode="markers+text", name=g or "", showlegend=g is not None, text=texts,
            textposition=[pos.get(i, "top center") for i in idx], textfont=dict(size=11.5, color=t["ink2"]),
            cliponaxis=False,
            marker=dict(size=px.loc[idx], color=color, opacity=0.85, line=dict(width=2, color=t["surface"])),
            hovertext=hv.loc[idx].tolist(), hovertemplate="%{hovertext}<extra></extra>"))
    if ref:
        _ref_line(fig, t, y=ref[1], label=ref[0], label_at=ref_at, below=ref_below)
    fig.update_layout(**_base(t, height, legend=group is not None, margin=dict(r=16)))
    fig.update_yaxes(range=[y0, y1])
    fig.update_xaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, showline=True, linecolor=t["axis"], ticks="",
                     range=[x0, x1], ticksuffix=x_suffix,
                     tickformat=x_tickformat, fixedrange=True, tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text=x_title, font=dict(size=12, color=t["ink2"]), standoff=6))
    fig.update_yaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, ticks="", tickformat=y_tickformat,
                     ticksuffix=y_suffix, fixedrange=True, automargin=True,
                     tickfont=dict(size=12, color=t["ink2"]),
                     title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8))
    _apply_sel(fig, members, sel)
    return fig


# ----------------------------------------------------------------------------- biểu đồ trang Khách hàng & Lợi nhuận
def mix_bar(items: list[tuple[str, float, str]], t: dict, *, fmt_value, fmt_share, sel: Sel | None = None,
            height: int = 104) -> go.Figure:
    """Một tổng chia phần (vd. doanh thu theo kênh) dạng thanh chồng 100%, bấm vào từng phần để lọc."""
    shown = [(n, v, c) for n, v, c in items if v and v > 0]
    total = sum(v for _, v, _ in shown) or 1.0
    fig = go.Figure()
    for n, v, c in shown:
        share = v / total
        fig.add_trace(go.Bar(
            y=[""], x=[share * 100], orientation="h", name=f"{html.escape(n)}  <b>{html.escape(fmt_value(v))}</b>",
            width=0.7, marker=dict(color=c, line=dict(width=2, color=t["surface"])),
            text=[fmt_share(share) if share >= 0.06 else ""], textposition="inside", insidetextanchor="middle",
            textfont=dict(size=13, color=_label_color(c, t)),
            hovertext=[f"<b>{html.escape(n)}</b><br>{fmt_value(v)} · {fmt_share(share)}"],
            hovertemplate="%{hovertext}<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True), barmode="stack", bargap=0.1)
    fig.update_xaxes(range=[0, 100], visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True)
    _apply_sel(fig, [[n] for n, _, _ in shown], sel, text_dim=t["ink2"])
    return fig


def stacked_columns(wide: pd.DataFrame, colors: dict, t: dict, *, scale: float = 1e6, value_fmt: str = ",.1f",
                    suffix: str = " tr ₫", y_title: str = "", x_tickformat: str = "%m/%Y",
                    x_hoverformat: str = "Tháng %m/%Y", height: int = 340) -> go.Figure:
    """Cột chồng theo giá trị tuyệt đối theo thời gian (vd. doanh thu khách mới + khách quay lại)."""
    names = [n for n in colors if n in wide.columns]
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Bar(x=wide.index, y=wide[n] / scale, name=n,
                             marker=dict(color=colors[n], line=dict(width=1.5, color=t["surface"])),
                             hovertemplate=f"{html.escape(n)}: %{{y:{value_fmt}}}{suffix}<extra></extra>"))
    fig.update_layout(**_base(t, height, legend=True), barmode="stack", bargap=0.42, hovermode="x unified")
    fig.update_xaxes(showgrid=False, showline=True, linecolor=t["axis"], ticks="", tickformat=x_tickformat,
                     hoverformat=x_hoverformat, tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     fixedrange=True)
    fig.update_yaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, tickformat=",.0f", fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8))
    return fig


def histogram_columns(starts: list[float], counts: list[float], t: dict, *, bin_width: float, hover: list[str],
                      ref: tuple[str, float] | None = None, x_title: str = "", y_title: str = "",
                      tick_step: int = 30, height: int = 300) -> go.Figure:
    """Cột phân bố (histogram tính sẵn) trên trục số, kèm đường tham chiếu (vd. trung vị)."""
    centers = [a + bin_width / 2 for a in starts]
    fig = go.Figure(go.Bar(
        x=centers, y=counts, width=bin_width * 0.84, marker=dict(color=t["neutral"], cornerradius=3, line=dict(width=0)),
        hovertext=hover, hovertemplate="%{hovertext}<extra></extra>"))
    if ref:
        _ref_line(fig, t, x=ref[1], label=ref[0])
    hi = (max(starts) + bin_width) if len(starts) else 1
    fig.update_layout(**_base(t, height, margin=dict(t=30 if ref else 8, r=16)), bargap=0)
    fig.update_xaxes(range=[0, hi], tickvals=list(range(0, int(hi) + 1, tick_step)), showgrid=False, showline=True,
                     linecolor=t["axis"], ticks="", fixedrange=True, tickfont=dict(size=12, color=t["ink2"]),
                     automargin=True, title=dict(text=x_title, font=dict(size=12, color=t["ink2"]), standoff=6))
    fig.update_yaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, ticks="", tickformat=",.0f", fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8))
    return fig


def cohort_heatmap(rate: pd.DataFrame, size: pd.Series, t: dict, *, fmt_count) -> go.Figure | None:
    """Ma trận cohort: hàng = tháng mua đầu (kèm hàng bình quân), cột = tháng thứ k sau đó, ô = % khách quay lại mua.
    Bỏ cột tháng đầu (luôn 100%); ô chưa đủ thời gian quan sát để trống."""
    cols = [k for k in rate.columns if k >= 1]
    r = (rate[cols] * 100).dropna(how="all")
    if r.empty or not cols:
        return None
    sz = size.reindex(r.index)
    avg = pd.Series({k: np.average(r[k].dropna(), weights=sz[r[k].notna()]) if r[k].notna().any() else np.nan
                     for k in cols})
    rows = [("Bình quân", avg, int(sz.sum()))] + [(f"{c:%m/%Y}", r.loc[c], int(sz.loc[c])) for c in r.index]
    z = np.array([v.to_numpy(dtype=float) for _, v, _ in rows])
    labels = [lab for lab, _, _ in rows]
    text = [["" if not np.isfinite(v) else f"{v:.0f}%" for v in row] for row in z]
    hover = [[(f"<b>{'Bình quân các cohort' if i == 0 else 'Khách mua lần đầu tháng ' + lab}</b>"
               f" · {fmt_count(n)} khách<br>Tháng thứ {k} sau đó: {_vn(z[i][j])}% có mua lại"
               if np.isfinite(z[i][j]) else "") for j, k in enumerate(cols)]
             for i, (lab, _, n) in enumerate(rows)]
    finite = z[1:][np.isfinite(z[1:])]
    zmax = float(np.percentile(finite, 95)) if finite.size else 1.0
    fig = go.Figure(go.Heatmap(
        z=z, x=[f"+{k}" for k in cols], y=labels, colorscale=SEQ_BLUE, zmin=0, zmax=max(zmax, 1.0), xgap=2, ygap=2,
        text=text, texttemplate="%{text}", textfont=dict(size=11.5), hoverongaps=False, customdata=hover,
        hovertemplate="%{customdata}<extra></extra>",
        colorbar=dict(title=dict(text="% quay lại", side="top", font=dict(size=11, color=t["ink2"])), thickness=10,
                      len=0.9, outlinewidth=0, ticksuffix="%", tickfont=dict(size=11, color=t["ink2"]))))
    fig.add_shape(type="line", x0=-0.5, x1=len(cols) - 0.5, y0=0.5, y1=0.5, xref="x", yref="y",
                  line=dict(color=t["surface"], width=4), layer="above")
    fig.update_layout(**_base(t, 30 * len(rows) + 70, margin=dict(r=8, t=8)))
    fig.update_xaxes(type="category", side="top", showgrid=False, ticks="", fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True,
                     title=dict(text="số tháng sau tháng mua đầu tiên", font=dict(size=12, color=t["ink2"]),
                                standoff=4))
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", fixedrange=True, automargin=True,
                     tickfont=dict(size=12, color=t["ink"]), ticksuffix=" ")
    return fig


def pnl_structure(cp: pd.DataFrame, t: dict, *, fmt_value, sel: Sel | None = None) -> go.Figure:
    """Cấu trúc lãi/lỗ từng kênh theo % doanh thu thuần: giá vốn + phí + quảng cáo + lãi = 100%.
    Kênh lỗ: chi phí vượt mốc 100% và phần lỗ (đỏ) nằm bên trái mốc 0."""
    names = list(cp.index)
    rev = cp["rev"].replace(0, np.nan)
    parts = [("Giá vốn", "cogs"), ("Phí sàn & thanh toán", "fees"), ("Quảng cáo", "ads")]
    contrib = cp["contrib"] / rev * 100
    fig = go.Figure()

    def add(label, vals, amounts, color, ink, outside=False):
        fig.add_trace(go.Bar(
            y=names, x=vals, name=label, orientation="h", width=0.56,
            marker=dict(color=color, line=dict(width=1.5, color=t["surface"])),
            text=[(f"{v:.0f}%".replace("-", "−") if np.isfinite(v) and (outside or abs(v) >= 7) else "")
                  for v in vals],
            textposition="outside" if outside else "inside", insidetextanchor="middle", textangle=0,
            cliponaxis=False, textfont=dict(size=12, color=t["ink"] if outside else ink),
            hovertext=[f"<b>{html.escape(n)}</b> · {label}<br>{fmt_value(a)} · {_vn(v)}% doanh thu"
                       for n, a, v in zip(names, amounts, vals)],
            hovertemplate="%{hovertext}<extra></extra>"))

    for label, col in parts:
        color = COST_COLORS[label]
        add(label, (cp[col] / rev * 100).to_numpy(), cp[col].to_numpy(), color,
            "#ffffff" if color == COST_COLORS["Giá vốn"] else "#212529")
    add("Lãi sau quảng cáo", contrib.where(contrib >= 0).to_numpy(), cp["contrib"].to_numpy(), PROFIT_COLOR, "#ffffff")
    add("Lỗ sau quảng cáo", contrib.where(contrib < 0).to_numpy(), cp["contrib"].to_numpy(), LOSS_COLOR, "#ffffff",
        outside=True)
    costs = ((cp["cogs"] + cp["fees"] + cp["ads"]) / rev * 100).max()
    lo = min(0.0, float(np.nanmin(contrib.to_numpy())) if contrib.notna().any() else 0.0)
    hi = max(100.0, float(costs) if np.isfinite(costs) else 100.0)
    _ref_line(fig, t, x=100, label="100% doanh thu")
    fig.update_layout(**_base(t, 52 * len(names) + 76, legend=True, margin=dict(t=56, r=16)), barmode="relative",
                      bargap=0.3, uniformtext=dict(minsize=10, mode="hide"))
    fig.update_layout(legend=dict(y=1.13))
    fig.update_xaxes(range=[lo - 12 if lo < 0 else -1, hi + 4], ticksuffix="%", tickformat=",.0f", showgrid=True,
                     gridcolor=t["grid"], zeroline=True, zerolinecolor=t["ink2"], zerolinewidth=1, fixedrange=True,
                     tickfont=dict(size=12, color=t["ink2"]), automargin=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", tickfont=dict(size=12.5, color=t["ink"]),
                     automargin=True, fixedrange=True, ticksuffix="  ")
    _apply_sel(fig, [names] * len(fig.data), sel, text_dim=t["ink2"])
    return fig


def _line_label_side(wide: pd.DataFrame, y: float) -> str:
    """Phía (trái/phải) đặt nhãn đường tham chiếu ngang để ít bị các đường dữ liệu cắt qua: đếm điểm nằm trong
    dải ngay trên đường và đoạn nối cắt ngang đường ở 1/5 đầu và 1/5 cuối trục x."""
    v = wide.to_numpy(dtype=float)
    if not v.size or not np.isfinite(v).any():
        return "right"
    band = (np.nanmax(v) - np.nanmin(v)) * 0.14 or 1.0
    k = max(2, len(v) // 5 + 1)

    def hits(part):
        inside = int(((part >= y - band * 0.25) & (part <= y + band)).sum())
        sg = np.sign(part - y)
        cross = int(((sg[1:] != sg[:-1]) & np.isfinite(sg[1:]) & np.isfinite(sg[:-1])).sum())
        return inside + cross

    return "left" if hits(v[:k]) < hits(v[-k:]) else "right"


def point_lines(wide: pd.DataFrame, colors: dict, t: dict, *, y_title: str, hover: dict[str, list[str]],
                x_title: str = "", tickvals: list | None = None, ticktext: list | None = None,
                x_tickformat: str | None = None, y_tickformat: str = ",.0f", y_suffix: str = "",
                ref: tuple[str, float] | None = None, height: int = 340, sel: Sel | None = None) -> go.Figure:
    """Đường có điểm đánh dấu theo nhóm (vd. kênh); bấm vào điểm của một đường để lọc theo nhóm đó."""
    names = [n for n in colors if n in wide.columns and wide[n].notna().any()]
    chosen = set(sel.selected) if sel else set()
    fig = go.Figure()
    for n in names:
        fig.add_trace(go.Scatter(
            x=wide.index, y=wide[n], name=n, mode="lines+markers", connectgaps=False,
            line=dict(color=colors[n], width=2), opacity=1 if (not chosen or n in chosen) else 0.25,
            marker=dict(size=8, color=colors[n], line=dict(width=1.5, color=t["surface"])),
            hovertext=hover.get(n), hovertemplate="%{hovertext}<extra></extra>"))
    if ref:
        _ref_line(fig, t, y=ref[1], label=ref[0], label_side=_line_label_side(wide[names], ref[1]))
    fig.update_layout(**_base(t, height, legend=len(names) > 1, margin=dict(r=16)), hovermode="closest")
    fig.update_xaxes(showgrid=False, showline=True, linecolor=t["axis"], ticks="", fixedrange=True, automargin=True,
                     zeroline=False, tickfont=dict(size=12, color=t["ink2"]), tickvals=tickvals, ticktext=ticktext,
                     tickformat=x_tickformat, title=dict(text=x_title, font=dict(size=12, color=t["ink2"]), standoff=6))
    fig.update_yaxes(showgrid=True, gridcolor=t["grid"], zeroline=False, ticks="", tickformat=y_tickformat,
                     ticksuffix=y_suffix, fixedrange=True, automargin=True, tickfont=dict(size=12, color=t["ink2"]),
                     title=dict(text=y_title, font=dict(size=12, color=t["ink2"]), standoff=8))
    _apply_sel(fig, [[n] * len(wide) for n in names], sel, dim_markers=False)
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
