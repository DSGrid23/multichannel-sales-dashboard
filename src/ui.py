"""Thành phần giao diện theo phong cách AdminLTE (Bootstrap 5): content header, small-box, info-box, card, footer."""
from __future__ import annotations

import html
import re
from contextlib import contextmanager

import numpy as np
import streamlit as st

ICON_FONT = "'Material Symbols Rounded'"

CSS = """
:root{
  --lte-primary:#0d6efd; --lte-success:#198754; --lte-warning:#ffc107; --lte-danger:#dc3545; --lte-info:#0dcaf0;
  --lte-secondary:#6c757d; --lte-teal:#20c997; --lte-indigo:#6610f2;
  --lte-body:#f4f6f9; --lte-text:#212529; --lte-muted:#6c757d; --lte-border:#dee2e6; --lte-line:rgba(0,0,0,.125);
  --lte-shadow:0 0 1px rgba(0,0,0,.125), 0 1px 3px rgba(0,0,0,.2);
  --good:#198754; --bad:#dc3545;
}
[data-testid="stMainBlockContainer"]{padding-top:1.25rem; padding-bottom:2rem; max-width:1480px;}
[data-testid="stHeader"]{background:transparent;}

/* ---------- Sidebar tối kiểu AdminLTE ---------- */
[data-testid="stSidebar"]{box-shadow:0 14px 28px rgba(0,0,0,.25), 0 10px 10px rgba(0,0,0,.22);}
[data-testid="stSidebarHeader"]{border-bottom:1px solid #4b545c; margin-bottom:.5rem;}
[data-testid="stNavSectionHeader"]{color:#8c959d !important; text-transform:uppercase; font-size:.78rem !important;
  letter-spacing:.06em; font-weight:600;}
[data-testid="stSidebarNavLink"]{border-radius:.375rem; margin:1px 0; transition:background .15s;}
[data-testid="stSidebarNavLink"]:hover{background:rgba(255,255,255,.08) !important;}
[data-testid="stSidebarNavLink"][aria-current="page"]{background:var(--lte-primary) !important;
  box-shadow:0 1px 3px rgba(0,0,0,.12), 0 1px 2px rgba(0,0,0,.24);}
[data-testid="stSidebarNavLink"][aria-current="page"] *{color:#fff !important;}
.sb-card{background:#3f474e; border:1px solid #4b545c; border-radius:.375rem; padding:10px 12px; font-size:13px;
  color:#c2c7d0; line-height:1.6;}
.sb-card b{color:#fff;}
.sb-title{font-size:.75rem; letter-spacing:.06em; text-transform:uppercase; color:#8c959d; font-weight:600; margin-bottom:2px;}
.sb-foot{font-size:12px; color:#8c959d; line-height:1.55;}
.sb-foot b{color:#c2c7d0;}

/* ---------- Content header ---------- */
.lte-ch{display:flex; justify-content:space-between; align-items:flex-end; gap:16px; flex-wrap:wrap; margin:0 0 2px;}
.lte-ch-title{font-size:1.75rem; font-weight:400; color:var(--lte-text); line-height:1.2; margin:0;}
.lte-ch-sub{font-size:.9rem; color:var(--lte-muted); margin-top:6px; display:flex; flex-wrap:wrap; gap:6px; align-items:center;}
.lte-bc{font-size:.92rem; color:var(--lte-muted); white-space:nowrap;}
.lte-bc .home{color:var(--lte-primary);} .lte-bc .sep{padding:0 .5rem; color:#adb5bd;}
.badge{display:inline-flex; align-items:center; gap:4px; padding:.3em .6em; font-size:.75rem; font-weight:600;
  line-height:1; border-radius:.375rem; white-space:nowrap;}
.text-bg-primary{background:var(--lte-primary); color:#fff;} .text-bg-success{background:var(--lte-success); color:#fff;}
.text-bg-warning{background:var(--lte-warning); color:#212529;} .text-bg-danger{background:var(--lte-danger); color:#fff;}
.text-bg-info{background:var(--lte-info); color:#212529;} .text-bg-secondary{background:var(--lte-secondary); color:#fff;}
.text-bg-light{background:#f8f9fa; color:#212529; border:1px solid var(--lte-border);}

/* ---------- Small box ---------- */
.sbx-grid{display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:16px;}
.sbx{position:relative; border-radius:.375rem; box-shadow:var(--lte-shadow); overflow:hidden; display:flex;
  flex-direction:column; color:#fff;}
.sbx-inner{padding:12px 14px 8px; position:relative; z-index:1;}
.sbx-value{font-size:2.05rem; font-weight:700; line-height:1.15; white-space:nowrap; margin:0 0 6px;}
.sbx-label{font-size:1rem; opacity:.95;}
.sbx-icon{position:absolute; right:12px; top:12px; font-family:'Material Symbols Rounded'; font-size:68px; line-height:1;
  color:rgba(0,0,0,.15); transition:transform .3s linear; user-select:none;}
.sbx:hover .sbx-icon{transform:scale(1.1);}
.sbx-foot{background:rgba(0,0,0,.1); padding:5px 12px; font-size:.85rem; color:rgba(255,255,255,.92);
  text-align:center; position:relative; z-index:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.bg-primary{background:var(--lte-primary);} .bg-success{background:var(--lte-success);} .bg-danger{background:var(--lte-danger);}
.bg-warning{background:var(--lte-warning); color:#1f2d3d;} .bg-warning .sbx-foot{color:rgba(31,45,61,.85);}
.bg-info{background:var(--lte-info); color:#1f2d3d;} .bg-info .sbx-foot{color:rgba(31,45,61,.85);}
.bg-secondary{background:var(--lte-secondary);} .bg-teal{background:var(--lte-teal); color:#1f2d3d;}
.bg-indigo{background:var(--lte-indigo);}

/* ---------- Info box ---------- */
.ibx-grid{display:grid; grid-template-columns:repeat(auto-fit,minmax(225px,1fr)); gap:16px;}
.ibx{background:#fff; border-radius:.375rem; box-shadow:var(--lte-shadow); display:flex; align-items:center; gap:12px;
  padding:9px; min-height:80px; min-width:0;}
.ibx-icon{width:64px; height:64px; border-radius:.375rem; display:flex; align-items:center; justify-content:center;
  font-family:'Material Symbols Rounded'; font-size:32px; flex:none; box-shadow:0 1px 3px rgba(0,0,0,.12);}
.ibx-body{min-width:0;}
.ibx-text{font-size:.92rem; color:var(--lte-text); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.ibx-num{font-size:1.15rem; font-weight:700; color:var(--lte-text); white-space:nowrap;}
.ibx-sub{font-size:.78rem; color:var(--lte-muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
.ibx .up{color:var(--good); font-weight:600;} .ibx .down{color:var(--bad); font-weight:600;}

/* ---------- Card (st.container(border=True, key="card_…")) ---------- */
[class*="st-key-card_"]{background:#fff; border:0 !important; border-radius:.375rem !important;
  box-shadow:var(--lte-shadow); padding:0 16px 12px !important;}
[class*="__primary"]{border-top:3px solid var(--lte-primary) !important;}
[class*="__success"]{border-top:3px solid var(--lte-success) !important;}
[class*="__warning"]{border-top:3px solid var(--lte-warning) !important;}
[class*="__danger"]{border-top:3px solid var(--lte-danger) !important;}
[class*="__info"]{border-top:3px solid var(--lte-info) !important;}
[class*="__secondary"]{border-top:3px solid var(--lte-secondary) !important;}
.cd-head{display:flex; justify-content:space-between; align-items:center; gap:10px; margin:0 -16px 2px;
  padding:11px 16px; border-bottom:1px solid var(--lte-line);}
.cd-title{font-size:1.06rem; font-weight:500; color:var(--lte-text); display:flex; align-items:center; gap:8px; line-height:1.3;}
.cd-title .ic{font-family:'Material Symbols Rounded'; font-size:20px; color:var(--lte-muted);}
.cd-sub{font-size:.8rem; color:var(--lte-muted);}
.cd-head>div:last-child{display:flex; align-items:center; justify-content:flex-end; flex-wrap:wrap; gap:4px 8px; text-align:right;}
[class*="st-key-card_"] [data-testid="stExpander"] details{border:none; border-top:1px solid var(--lte-line);
  border-radius:0; background:transparent;}
[class*="st-key-card_"] [data-testid="stExpander"] summary{padding-left:0; color:var(--lte-muted);}

/* ---------- Biểu đồ bấm được để lọc (key bắt đầu bằng xf_) ---------- */
[class*="st-key-xf_"] .nsewdrag, [class*="st-key-xf_"] .geo .bglayer rect, [class*="st-key-xf_"] .choroplethlocation{
  cursor:pointer !important;}
.cd-pick{display:inline-flex; align-items:center; gap:3px; font-size:.74rem; font-weight:600; color:#0b5ed7;
  background:#e7f1ff; border-radius:.25rem; padding:2px 7px 2px 5px; white-space:nowrap;}
.cd-pick .ic{font-family:'Material Symbols Rounded'; font-size:15px; line-height:1;}

/* ---------- Bảng HTML gọn (chữ dài được xuống dòng) ---------- */
.lte-tbl{width:100%; border-collapse:collapse; font-size:.86rem; color:var(--lte-text);}
.lte-tbl th{font-weight:600; font-size:.78rem; color:var(--lte-muted); text-align:left; padding:6px 8px;
  border-bottom:1px solid var(--lte-line); white-space:nowrap;}
.lte-tbl td{padding:7px 8px; border-bottom:1px solid var(--lte-line); vertical-align:top; line-height:1.35;}
.lte-tbl tr:last-child td{border-bottom:none;}
.lte-tbl .num{text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap;}
.lte-tbl .sub{display:block; color:var(--lte-muted); font-size:.78rem; margin-top:1px;}

/* ---------- Thanh bộ lọc ---------- */
[class*="st-key-filterbar"]{background:#fff; border:0 !important; border-radius:.375rem !important; box-shadow:var(--lte-shadow);
  padding:10px 16px 4px !important; border-left:3px solid var(--lte-primary) !important;}
[class*="st-key-filterbar"] [data-testid="stWidgetLabel"] p{font-size:.78rem; font-weight:600; color:var(--lte-muted);
  text-transform:uppercase; letter-spacing:.04em;}
.af{font-size:.85rem; color:var(--lte-muted); margin:0; line-height:1.7; padding-top:6px; border-top:1px solid #f1f3f5;}
.af b{color:var(--lte-text); font-weight:600;}

/* ---------- Danh sách nhận định ---------- */
.ins{list-style:none; padding:0; margin:0;}
.ins li{display:flex; gap:10px; padding:9px 0; border-bottom:1px solid #f1f3f5; font-size:.9rem; color:#343a40; line-height:1.5;}
.ins li:last-child{border-bottom:none;}
.ins .ic{font-family:'Material Symbols Rounded'; font-size:19px; color:var(--lte-primary); flex:none; line-height:1.2;}
.ins b{color:var(--lte-text);}

/* ---------- Các bước xử lý (timeline ngang) ---------- */
.steps{display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:10px;}
.step{border:1px solid var(--lte-border); border-radius:.375rem; padding:10px 12px; background:#fff; position:relative;}
.step-n{width:26px; height:26px; border-radius:50%; color:#fff; font-size:.8rem; font-weight:700; display:flex;
  align-items:center; justify-content:center; margin-bottom:6px;}
.step-t{font-size:.92rem; font-weight:600; color:var(--lte-text); margin-bottom:2px;}
.step-d{font-size:.8rem; color:var(--lte-muted); line-height:1.45;}

/* ---------- Ô số liệu nhỏ trong thẻ ---------- */
.stat-row{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin:2px 0 4px;}
.stat{background:#f8f9fa; border:1px solid #e9ecef; border-radius:.375rem; padding:8px 10px; min-width:0;}
.stat-l{font-size:.72rem; color:var(--lte-muted); text-transform:uppercase; letter-spacing:.03em; white-space:nowrap;
  overflow:hidden; text-overflow:ellipsis;}
.stat-v{font-size:1.08rem; font-weight:700; color:var(--lte-text); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}

/* ---------- Footer ---------- */
.lte-foot{background:#fff; border-top:1px solid var(--lte-border); padding:12px 16px; color:#869099; font-size:.88rem;
  display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; border-radius:.375rem; box-shadow:var(--lte-shadow);}
.lte-foot b{color:#343a40;}

@media (max-width: 900px){ .steps{grid-template-columns:repeat(2,minmax(0,1fr));} .lte-ch{align-items:flex-start;} }
"""


def inject_css() -> None:
    st.html(f"<style>{CSS}</style>")


def _md(text: str) -> str:
    """Escape rồi đổi **đậm** -> <b>đậm</b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text))


def content_header(title: str, section: str, badges: list[tuple[str, str]]) -> None:
    badge_html = "".join(f'<span class="badge text-bg-{kind}">{html.escape(text)}</span>' for text, kind in badges)
    st.html(f'<div class="lte-ch"><div><div class="lte-ch-title">{html.escape(title)}</div>'
            f'<div class="lte-ch-sub">{badge_html}</div></div>'
            f'<div class="lte-bc"><span class="home">Trang chủ</span><span class="sep">/</span>{html.escape(section)}'
            f'<span class="sep">/</span>{html.escape(title)}</div></div>')


@contextmanager
def card(key: str, title: str | None = None, *, icon: str | None = None, badge: str | None = None,
         sub: str | None = None, outline: str | None = None, pick: str | None = None):
    """Thẻ AdminLTE. outline: primary/success/warning/danger/info/secondary → viền màu phía trên.
    pick: nhãn nhỏ "Bấm để lọc …" cho thẻ có biểu đồ bấm được."""
    full_key = f"card_{key}" + (f"__{outline}" if outline else "")
    with st.container(border=True, key=full_key):
        if title:
            card_head(title, icon=icon, badge=badge, sub=sub, pick=pick)
        yield


def card_head(title: str, *, icon: str | None = None, badge: str | None = None, sub: str | None = None,
              pick: str | None = None) -> None:
    ic = f'<span class="ic">{icon}</span>' if icon else ""
    right = ""
    if sub:
        right += f'<span class="cd-sub">{html.escape(sub)}</span>'
    if badge:
        right += f'<span class="badge text-bg-light">{html.escape(badge)}</span>'
    if pick:
        right += (f'<span class="cd-pick" title="Bấm vào biểu đồ để lọc cả trang; bấm lại để bỏ chọn">'
                  f'<span class="ic">touch_app</span>{html.escape(pick)}</span>')
    st.html(f'<div class="cd-head"><div class="cd-title">{ic}{html.escape(title)}</div><div>{right}</div></div>')


def table(columns: list[tuple[str, str]], rows: list[list[str]]) -> None:
    """Bảng HTML gọn. columns: (tiêu đề, "num" | "text"); ô là HTML đã escape sẵn."""
    head = "".join(f'<th class="{"num" if a == "num" else ""}">{html.escape(c)}</th>' for c, a in columns)
    body = "".join("<tr>" + "".join(f'<td class="{"num" if a == "num" else ""}">{v}</td>'
                                    for v, (_, a) in zip(r, columns)) + "</tr>" for r in rows)
    st.html(f'<table class="lte-tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')


def small_boxes(items: list[dict]) -> None:
    """items: value, label, icon (Material Symbols), color (primary/success/warning/danger/info), foot, [help]"""
    cells = []
    for it in items:
        tip = f' title="{html.escape(it["help"])}"' if it.get("help") else ""
        cells.append(f'<div class="sbx bg-{it["color"]}"{tip}><div class="sbx-inner">'
                     f'<div class="sbx-value">{html.escape(it["value"])}</div>'
                     f'<div class="sbx-label">{html.escape(it["label"])}</div></div>'
                     f'<span class="sbx-icon" aria-hidden="true">{it["icon"]}</span>'
                     f'<div class="sbx-foot">{html.escape(it.get("foot", ""))}</div></div>')
    st.html('<div class="sbx-grid">' + "".join(cells) + "</div>")


def info_boxes(items: list[dict]) -> None:
    """items: icon, color, text, number, [sub], [trend=(text, 'up'|'down')], [help]"""
    cells = []
    for it in items:
        tip = f' title="{html.escape(it["help"])}"' if it.get("help") else ""
        sub = ""
        if it.get("trend"):
            text, direction = it["trend"]
            arrow = "▲" if direction == "up" else "▼"
            sub += f'<span class="{direction}">{arrow} {html.escape(text)}</span> '
        if it.get("sub"):
            sub += html.escape(it["sub"])
        cells.append(f'<div class="ibx"{tip}><span class="ibx-icon text-bg-{it["color"]}" aria-hidden="true">{it["icon"]}</span>'
                     f'<div class="ibx-body"><div class="ibx-text">{html.escape(it["text"])}</div>'
                     f'<div class="ibx-num">{html.escape(it["number"])}</div>'
                     f'<div class="ibx-sub">{sub}</div></div></div>')
    st.html('<div class="ibx-grid">' + "".join(cells) + "</div>")


def insights(items: list[str], icon: str = "insights") -> None:
    if not items:
        st.caption("Chưa đủ dữ liệu để rút ra nhận định.")
        return
    lis = "".join(f'<li><span class="ic">{icon}</span><span>{_md(t)}</span></li>' for t in items)
    st.html(f'<ul class="ins">{lis}</ul>')


def active_filters(period_label: str, parts: list[tuple[str, list[str]]], all_text: str) -> None:
    body = f'<span class="badge text-bg-primary">{html.escape(period_label)}</span> '
    chosen = [(n, v) for n, v in parts if v]
    if chosen:
        for name, vals in chosen:
            shown = ", ".join(vals[:3]) + (f" +{len(vals) - 3}" if len(vals) > 3 else "")
            body += f' <b>{html.escape(name)}:</b> {html.escape(shown)} ·'
        body = body.rstrip(" ·")
    else:
        body += f" {html.escape(all_text)}"
    st.html(f'<div class="af">{body}</div>')


def steps(items: list[tuple[str, str, str]]) -> None:
    """items: (tiêu đề, mô tả, màu nền bước)"""
    colors = {"primary": "#0d6efd", "info": "#0aa2c0", "success": "#198754", "warning": "#e0a800",
              "danger": "#dc3545", "secondary": "#6c757d", "indigo": "#6610f2"}
    cells = "".join(f'<div class="step"><div class="step-n" style="background:{colors.get(c, "#0d6efd")}">{i}</div>'
                    f'<div class="step-t">{html.escape(t)}</div><div class="step-d">{html.escape(d)}</div></div>'
                    for i, (t, d, c) in enumerate(items, 1))
    st.html(f'<div class="steps">{cells}</div>')


def stat_row(items: list[tuple[str, str]], cols: int = 3) -> None:
    cells = "".join(f'<div class="stat"><div class="stat-l">{html.escape(l)}</div><div class="stat-v" '
                    f'title="{html.escape(v)}">{html.escape(v)}</div></div>' for l, v in items)
    st.html(f'<div class="stat-row" style="grid-template-columns:repeat({cols},minmax(0,1fr))">{cells}</div>')


def sidebar_status(lines: list[str]) -> None:
    body = "<br>".join(_md(x) for x in lines)
    st.html(f'<div class="sb-card"><div class="sb-title">Trạng thái dữ liệu</div>{body}</div>')


def sidebar_foot(text: str) -> None:
    st.html(f'<div class="sb-foot">{_md(text)}</div>')


def footer(left: str, right: str = "") -> None:
    right_html = f"<span>{_md(right)}</span>" if right else ""
    st.html(f'<div class="lte-foot"><span>{_md(left)}</span>{right_html}</div>')


def delta_info(cur, prev, kind: str = "pct", higher_is_better: bool | None = True):
    """(text, 'up'|'down'|'flat', 'good'|'bad'|'flat') hoặc None nếu không so sánh được."""
    if cur is None or prev is None:
        return None
    try:
        cur, prev = float(cur), float(prev)
    except (TypeError, ValueError):
        return None
    if not (np.isfinite(cur) and np.isfinite(prev)):
        return None
    from src.metrics import fmt_num
    if kind == "pct":
        if prev == 0:
            return None
        ch = cur / prev - 1
        text, eps = f"{fmt_num(abs(ch) * 100, 1)}%", 0.0005
    elif kind == "pts":
        ch = (cur - prev) * 100
        text, eps = f"{fmt_num(abs(ch), 1)} điểm %", 0.05
    else:
        ch = cur - prev
        text, eps = f"{fmt_num(abs(ch), 2)}x", 0.005
    if abs(ch) < eps:
        return text, "flat", "flat"
    direction = "up" if ch > 0 else "down"
    tone = "flat" if higher_is_better is None else ("good" if (direction == "up") == higher_is_better else "bad")
    return text, direction, tone


def delta_foot(d, fallback: str) -> str:
    """Chuỗi cho chân small-box."""
    if not d:
        return fallback
    text, direction, _ = d
    arrow = {"up": "▲", "down": "▼"}.get(direction, "●")
    return f"{arrow} {text} so với kỳ trước"
