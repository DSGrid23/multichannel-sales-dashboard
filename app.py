"""
Dashboard Bán hàng & Marketing Đa kênh — ứng dụng nhiều trang (Streamlit),
giao diện lấy cảm hứng từ AdminLTE: sidebar tối, small-box, info-box, card có viền màu.

Chạy local:   streamlit run app.py
Dữ liệu:      đặt file export (CSV/XLSX) vào data/raw/ rồi bấm "Làm mới dữ liệu"
"""
from __future__ import annotations

import html
import importlib
import json
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import pandas as pd
import streamlit as st

import settings
from src import charts as ch
from src import metrics as mx
from src import pipeline as pl
from src import ui


def _reload_if_changed(*modules) -> None:
    """Khi có bản code mới, Streamlit Cloud cập nhật file tại chỗ nhưng có thể vẫn giữ module cũ trong bộ nhớ
    (lỗi kiểu "module 'src.metrics' has no attribute ..."). Nạp lại module nào có file nguồn đã thay đổi."""
    for m in modules:
        mtime = Path(m.__file__).stat().st_mtime
        if getattr(m, "_src_mtime", None) != mtime:
            importlib.reload(m)
            m._src_mtime = mtime


_reload_if_changed(settings, pl, mx, ch, ui)   # pipeline trước metrics vì metrics lấy hằng số từ pipeline
from src.metrics import fmt_num, fmt_pct, fmt_vnd, fmt_x  # noqa: E402

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title=settings.APP_TITLE, page_icon="📊", layout="wide", initial_sidebar_state="expanded")
ui.inject_css()
st.logo(str(ROOT / "assets" / "logo.svg"), size="large", icon_image=str(ROOT / "assets" / "logo_icon.svg"))


# ============================================================================ dữ liệu
def raw_signature() -> tuple:
    """Dấu vân tay thư mục data/raw — thêm/đổi file là dashboard tự đọc lại."""
    return tuple((p.name, p.stat().st_size, int(p.stat().st_mtime)) for p in pl.list_input_files())


@st.cache_data(show_spinner="Đang đọc, làm sạch và hợp nhất dữ liệu…", max_entries=6)
def load_dataset(signature: tuple, uploads: tuple) -> pl.DatasetResult:
    base = [(p.name, p.read_bytes()) for p in pl.list_input_files()]
    return pl.build_dataset(base + list(uploads))


@st.cache_data(show_spinner=False, max_entries=3)
def excel_export(signature: tuple, uploads: tuple) -> bytes:
    return pl.to_excel_bytes(load_dataset(signature, uploads))


@st.cache_data(show_spinner=False, max_entries=3)
def csv_export(signature: tuple, uploads: tuple) -> bytes:
    return pl.to_csv_bytes(load_dataset(signature, uploads).orders)


@st.cache_data(show_spinner=False, max_entries=3)
def load_history(signature: tuple, uploads: tuple) -> pd.DataFrame:
    """Đơn hàng kèm thứ tự đơn của từng khách (đơn đầu/quay lại) và số ngày từ đơn trước — tính trên toàn bộ lịch sử."""
    return mx.add_customer_history(load_dataset(signature, uploads).orders)


@st.cache_data(show_spinner=False)
def load_geojson() -> dict:
    return json.loads((pl.MASTER_DIR / "vn_provinces_34.geojson").read_text(encoding="utf-8"))


ss = st.session_state
ss.setdefault("uploads", {})
ss.setdefault("uploader_key", 0)


def load_sample_updates() -> None:
    for p in pl.list_input_files(pl.UPDATE_DIR):
        ss.uploads[p.name] = p.read_bytes()


def clear_uploads() -> None:
    ss.uploads = {}
    ss.uploader_key += 1


def refresh_data() -> None:
    st.cache_data.clear()


T = ch.TOKENS["light"]
CH_COLORS, PF_COLORS, STATUS_COLORS = T["channel"], T["platform"], T["status"]

SIG = raw_signature()
UPS = tuple(sorted(ss.uploads.items()))
res = load_dataset(SIG, UPS)
orders, ads = res.orders, res.ads
if orders.empty:
    st.error("Chưa có dữ liệu. Hãy đặt file export vào thư mục `data/raw/` rồi bấm **Làm mới dữ liệu**.")
    st.stop()

GEO = load_geojson()
PROVINCE_NAMES = [f["properties"]["name"] for f in GEO["features"]]
DATA_START, DATA_END = orders["order_date"].min(), orders["order_date"].max()
PRODUCTS = pl.load_master()[0]
CATEGORIES = [c for c in PRODUCTS["category"].drop_duplicates() if c in set(orders["category"])]
REGIONS = ["Miền Bắc", "Miền Trung", "Miền Nam"]
CHANNEL_LAST = mx.channel_last_dates(orders)
N_FILES = res.summary["n_files"]


# ============================================================================ bộ lọc (giữ nguyên khi chuyển trang)
TIME_OPTIONS = ["Toàn bộ", "30 ngày gần nhất", "90 ngày gần nhất", "6 tháng gần nhất", "Từ đầu năm", "Tùy chọn"]
FILTER_DEFAULTS = {"f_time": "Toàn bộ", "f_channels": [], "f_categories": [], "f_products": [], "f_regions": [],
                   "f_provinces": [], "f_platforms": [], "f_campaigns": []}


def _restore(key: str, default) -> None:
    if key not in ss:
        value = ss.get(f"_keep_{key}", default)
        ss[key] = list(value) if isinstance(value, list) else value


def _bump(name: str = "_frev") -> None:
    """Tăng số phiên bản bộ lọc: biểu đồ bấm được gắn số này vào dữ liệu nên luôn nhận lần bấm kế tiếp."""
    ss[name] = ss.get(name, 0) + 1


def _keep(key: str) -> None:
    ss[f"_keep_{key}"] = ss.get(key)
    _bump()


LOCAL_PICKS = ("pick_day", "pick_segment")   # lựa chọn chỉ có tác dụng trong một trang


def reset_filters() -> None:
    for k, v in FILTER_DEFAULTS.items():
        ss[k] = list(v) if isinstance(v, list) else v
        ss[f"_keep_{k}"] = ss[k]
    for k in ("f_range", "_keep_f_range", *LOCAL_PICKS):
        ss.pop(k, None)
    _bump()


def clear_province() -> None:
    ss["f_provinces"] = []
    _keep("f_provinces")


def clear_local(state: str) -> None:
    ss[state] = None
    _bump(f"_rev_{state}")


# ============================================================================ lọc chéo: bấm vào biểu đồ để lọc
DIMS = {  # chiều lọc → (khóa bộ lọc trong session_state, thuộc tính của Filters)
    "channel": ("f_channels", "channels"), "category": ("f_categories", "categories"),
    "product": ("f_products", "products"), "region": ("f_regions", "regions"),
    "province": ("f_provinces", "provinces"), "platform": ("f_platforms", "platforms"),
    "campaign": ("f_campaigns", "campaigns"),
}


def _picked(chart_key: str) -> list | None:
    return ch.picked_members(ss.get(chart_key))


def _current(key: str) -> list:
    v = ss.get(key)
    return list((v if v is not None else ss.get(f"_keep_{key}")) or [])


def on_pick(chart_key: str, dim: str) -> None:
    """Bấm vào một phần tử → lọc cả trang theo phần tử đó (thay lựa chọn cũ); bấm lại phần tử đang lọc → bỏ lọc.
    Bộ lọc dùng chung với thanh bộ lọc nên được giữ khi chuyển trang và bỏ được bằng nút Đặt lại."""
    picked = _picked(chart_key)
    if picked is None:
        return
    key = DIMS[dim][0]
    ss[key] = ch.toggle_pick(picked, _current(key))
    if dim == "province" and ss[key]:
        ss["f_regions"] = []          # tỉnh đã thuộc một vùng, bỏ lọc vùng để không mâu thuẫn
        _keep("f_regions")
    _keep(key)


def on_pick_cell(chart_key: str, row_dim: str, col_dim: str) -> None:
    """Bấm vào ô heatmap → lọc theo cả hàng và cột (vd. danh mục × kênh); bấm lại ô đang lọc → bỏ cả hai."""
    picked = _picked(chart_key)
    if picked is None:
        return
    cells = [m for m in picked if isinstance(m, tuple) and len(m) == 2]
    rk, ck = DIMS[row_dim][0], DIMS[col_dim][0]
    if not cells or (_current(rk) == [cells[0][0]] and _current(ck) == [cells[0][1]]):
        ss[rk], ss[ck] = [], []
    else:
        ss[rk], ss[ck] = [cells[0][0]], [cells[0][1]]
    _keep(rk)
    _keep(ck)


def on_pick_local(chart_key: str, state: str) -> None:
    """Lựa chọn trong phạm vi một trang (ngày trên lịch, nhóm khách RFM): bấm để xem chi tiết, bấm lại để bỏ."""
    picked = _picked(chart_key)
    if picked is None:
        return
    ss[state] = None if not picked or ss.get(state) == picked[0] else picked[0]
    _bump(f"_rev_{state}")


def _custom_range_input() -> None:
    _restore("f_range", (DATA_START.date(), DATA_END.date()))
    r = ss.get("f_range")
    if not isinstance(r, (list, tuple)) or not r:
        r = (DATA_START.date(), DATA_END.date())
    lo, hi = DATA_START.date(), DATA_END.date()
    a = min(max(r[0], lo), hi)
    b = min(max(r[-1], lo), hi)
    ss["f_range"] = (a, b)
    st.date_input("Từ ngày – đến ngày", key="f_range", min_value=lo, max_value=hi, format="DD/MM/YYYY",
                  on_change=_keep, args=("f_range",))


def filter_bar_sales() -> None:
    for k, v in FILTER_DEFAULTS.items():
        _restore(k, v)
    cats = ss["f_categories"] or CATEGORIES
    prod_opts = PRODUCTS.loc[PRODUCTS["category"].isin(cats), "product_name"].tolist()
    regs = ss["f_regions"] or REGIONS + [pl.UNKNOWN]
    prov_opts = sorted(orders.loc[orders["region"].isin(regs), "province"].unique())
    for key, opts in (("f_products", prod_opts), ("f_provinces", prov_opts)):
        kept = [x for x in ss[key] if x in opts]
        if kept != ss[key]:          # vd. đổi danh mục làm sản phẩm đang chọn không còn thuộc danh mục
            ss[key] = kept
            _keep(key)
    with st.container(key="filterbar"):
        c = st.columns([1.2, 1.3, 1.35, 1.1, 1.15], vertical_alignment="bottom")
        c[0].selectbox("Khoảng thời gian", TIME_OPTIONS, key="f_time", on_change=_keep, args=("f_time",))
        c[1].multiselect("Kênh bán", pl.CHANNEL_ORDER, key="f_channels", placeholder="Tất cả kênh",
                         on_change=_keep, args=("f_channels",))
        c[2].multiselect("Danh mục", CATEGORIES, key="f_categories", placeholder="Tất cả danh mục",
                         on_change=_keep, args=("f_categories",))
        c[3].multiselect("Vùng", REGIONS, key="f_regions", placeholder="Tất cả vùng",
                         on_change=_keep, args=("f_regions",))
        n_more = len(ss["f_products"]) + len(ss["f_provinces"])
        with c[4].popover(f"Bộ lọc khác · {n_more}" if n_more else "Bộ lọc khác", icon=":material/tune:",
                          width="stretch"):
            st.multiselect("Sản phẩm", prod_opts, key="f_products", placeholder="Tất cả sản phẩm",
                           on_change=_keep, args=("f_products",))
            st.multiselect("Tỉnh/thành", prov_opts, key="f_provinces", placeholder="Tất cả tỉnh/thành",
                           on_change=_keep, args=("f_provinces",))
            st.caption("Mẹo: bấm trực tiếp vào thanh, bóng, ô hoặc tỉnh trên bản đồ ở các thẻ có nhãn "
                       "*Bấm để lọc*; bấm lại để bỏ chọn.")
        if ss["f_time"] == "Tùy chọn":
            r = st.columns([1.2, 4.9])
            with r[0]:
                _custom_range_input()
        summary_row([("Kênh", "f_channels"), ("Danh mục", "f_categories"), ("Vùng", "f_regions"),
                     ("Sản phẩm", "f_products"), ("Tỉnh/thành", "f_provinces")], "Tất cả kênh, danh mục và khu vực")


def filter_bar_ads() -> None:
    for k in ("f_time", "f_platforms", "f_campaigns"):
        _restore(k, FILTER_DEFAULTS[k])
    pf = ss["f_platforms"] or pl.PLATFORM_ORDER
    camp_opts = sorted(ads.loc[ads["platform"].isin(pf), "campaign"].dropna().unique())
    kept = [x for x in ss["f_campaigns"] if x in camp_opts]
    if kept != ss["f_campaigns"]:
        ss["f_campaigns"] = kept
        _keep("f_campaigns")
    with st.container(key="filterbar"):
        c = st.columns([1.2, 1.6, 2.6], vertical_alignment="bottom")
        c[0].selectbox("Khoảng thời gian", TIME_OPTIONS, key="f_time", on_change=_keep, args=("f_time",))
        c[1].multiselect("Nền tảng", pl.PLATFORM_ORDER, key="f_platforms", placeholder="Tất cả nền tảng",
                         on_change=_keep, args=("f_platforms",))
        c[2].multiselect("Chiến dịch", camp_opts, key="f_campaigns", placeholder="Tất cả chiến dịch",
                         on_change=_keep, args=("f_campaigns",))
        if ss["f_time"] == "Tùy chọn":
            r = st.columns([1.2, 4.2])
            with r[0]:
                _custom_range_input()
        summary_row([("Nền tảng", "f_platforms"), ("Chiến dịch", "f_campaigns")], "Tất cả nền tảng và chiến dịch")


def summary_row(parts: list[tuple[str, str]], all_text: str) -> None:
    """Dòng cuối thanh bộ lọc: khoảng thời gian + bộ lọc đang áp dụng, nút đặt lại bên phải."""
    period = compute_period()
    a, b = st.columns([6, 1], vertical_alignment="center")
    with a:
        ui.active_filters(f"{period.label()} · {period.days} ngày", [(n, list(ss.get(k) or [])) for n, k in parts],
                          all_text)
    b.button("Đặt lại", icon=":material/restart_alt:", on_click=reset_filters, type="tertiary", width="stretch",
             help="Bỏ mọi bộ lọc, xem toàn bộ dữ liệu")


@dataclass
class Filters:
    period: mx.Period
    prev: mx.Period | None
    channels: list
    categories: list
    products: list
    regions: list
    provinces: list
    platforms: list
    campaigns: list


def compute_period() -> mx.Period:
    choice = ss.get("f_time") or ss.get("_keep_f_time") or "Toàn bộ"
    end = DATA_END
    if choice == "30 ngày gần nhất":
        start = end - pd.Timedelta(days=29)
    elif choice == "90 ngày gần nhất":
        start = end - pd.Timedelta(days=89)
    elif choice == "6 tháng gần nhất":
        start = end - pd.DateOffset(months=6) + pd.Timedelta(days=1)
    elif choice == "Từ đầu năm":
        start = pd.Timestamp(year=end.year, month=1, day=1)
    elif choice == "Tùy chọn":
        r = ss.get("f_range") or ss.get("_keep_f_range") or (DATA_START.date(), DATA_END.date())
        r = r if isinstance(r, (list, tuple)) and r else (DATA_START.date(), DATA_END.date())
        start, end = pd.Timestamp(r[0]), pd.Timestamp(r[-1])
    else:
        start = DATA_START
    start, end = max(pd.Timestamp(start), DATA_START), min(pd.Timestamp(end), DATA_END)
    return mx.Period(min(start, end), end)


def current_filters() -> Filters:
    period = compute_period()
    prev = period.previous()

    def get(k):
        v = ss.get(k)
        if v is None:
            v = ss.get(f"_keep_{k}")
        return list(v or [])

    return Filters(period, prev if prev.start >= DATA_START else None, get("f_channels"), get("f_categories"),
                   get("f_products"), get("f_regions"), get("f_provinces"), get("f_platforms"), get("f_campaigns"))


F: Filters  # gán trước khi chạy trang


def sales_lines(prev: bool = False, with_province: bool = True, exclude: tuple = (),
                source: pd.DataFrame | None = None) -> pd.DataFrame | None:
    """Dòng đơn theo bộ lọc đang chọn. `exclude`: bỏ qua bộ lọc của các chiều này — dùng cho biểu đồ là nơi bấm
    chọn chiều đó (biểu đồ vẫn hiện đủ các phần tử, phần tử đang chọn được tô đậm)."""
    p = F.prev if prev else F.period
    if p is None:
        return None
    ex = set(exclude)
    if not with_province:
        ex.add("province")
    return mx.filter_lines(orders if source is None else source, p,
                           *[[] if d in ex else getattr(F, DIMS[d][1])
                             for d in ("channel", "category", "product", "region", "province")])


def sel(dim: str) -> ch.Sel:
    """Trạng thái chọn của một chiều lọc cho biểu đồ bấm được."""
    return ch.Sel(list(getattr(F, DIMS[dim][1])), ss.get("_frev", 0))


def sel_local(state: str) -> ch.Sel:
    v = ss.get(state)
    return ch.Sel([v] if v is not None else [], ss.get(f"_rev_{state}", 0))


def pick_chart(fig, key: str, on_select, *, config: dict | None = None, **kwargs) -> None:
    """Biểu đồ bấm được: key bắt đầu bằng xf_ (CSS đổi con trỏ thành bàn tay)."""
    st.plotly_chart(fig, config=config or ch.PLOTLY_CONFIG, theme=None, key=key, on_select=on_select,
                    selection_mode="points", **kwargs)


def plot_pick(fig, key: str, dim: str, **kwargs) -> None:
    pick_chart(fig, key, partial(on_pick, key, dim), **kwargs)


def with_selected(top: pd.Series, full: pd.Series, selected: list) -> pd.Series:
    """Top N + các phần tử đang chọn nằm ngoài top (để phần tử đang lọc luôn hiện trên biểu đồ)."""
    extra = [x for x in selected if x in full.index and x not in top.index]
    return pd.concat([top, full.loc[extra]]) if extra else top


def no_data() -> None:
    st.info("Không có dữ liệu phù hợp với bộ lọc đang chọn. Hãy nới khoảng thời gian hoặc bấm **Đặt lại**.",
            icon=":material/filter_alt_off:")


def plot(fig, key: str, **kwargs) -> None:
    st.plotly_chart(fig, config=kwargs.pop("config", ch.PLOTLY_CONFIG), theme=None, key=key, **kwargs)


def table_expander(df: pd.DataFrame, column_config: dict | None = None, label: str = "Bảng số liệu") -> None:
    with st.expander(label, icon=":material/table:"):
        st.dataframe(df, hide_index=True, width="stretch", column_config=column_config)


def grain_picker(key: str, default: str = "Tuần") -> str:
    return st.segmented_control("Độ chi tiết", mx.GRAINS, default=default, required=True, key=key,
                                label_visibility="collapsed")


def trend_x(grain: str) -> dict:
    return dict(x_tickformat="%m/%Y" if grain == "Tháng" else "%d/%m",
                x_hoverformat={"Ngày": "%d/%m/%Y", "Tuần": "Tuần từ %d/%m/%Y", "Tháng": "Tháng %m/%Y"}[grain])


def best_grain() -> str:
    return "Tháng" if len(mx.complete_months(F.period)) >= 3 else ("Tuần" if len(mx.complete_weeks(F.period)) >= 2 else "Ngày")


MONEY = st.column_config.NumberColumn  # rút gọn


# ============================================================================ TRANG: Tổng quan
def page_overview() -> None:
    lines = sales_lines()
    if lines.empty:
        return no_data()
    prev_lines = sales_lines(prev=True)
    k = mx.order_kpis(lines)
    kp = mx.order_kpis(prev_lines) if prev_lines is not None and len(prev_lines) else None

    def d(key, kind="pct", hib=True):
        return ui.delta_info(k[key], kp[key], kind, hib) if kp else None

    ui.small_boxes([
        dict(value=fmt_vnd(k["net_revenue"]), label="Doanh thu thuần", icon="payments", color="primary",
             foot=ui.delta_foot(d("net_revenue"), F.period.label()),
             help="Tiền hàng sau giảm giá của đơn Hoàn thành + Đang xử lý (không tính đơn hủy/hoàn)."),
        dict(value=fmt_num(k["orders_ok"]), label="Đơn thành công", icon="shopping_cart", color="success",
             foot=ui.delta_foot(d("orders_ok"), f"trên {fmt_num(k['orders_all'])} đơn đặt")),
        dict(value=fmt_vnd(k["aov"]), label="Giá trị đơn trung bình", icon="receipt_long", color="warning",
             foot=ui.delta_foot(d("aov"), "Doanh thu thuần ÷ đơn thành công")),
        dict(value=fmt_pct(k["bad_rate"]), label="Tỷ lệ hủy + hoàn", icon="assignment_return", color="danger",
             foot=ui.delta_foot(d("bad_rate", "pts", False), "Đơn hủy, hoàn ÷ tổng đơn đặt")),
    ])

    ads_p = mx.filter_ads(ads, F.period)
    ka = mx.ads_kpis(ads_p, mx.order_kpis(mx.filter_lines(orders, F.period))["net_revenue"])
    ok = mx.success(lines)
    prov = ok[ok["province"] != pl.UNKNOWN].groupby("province")["amount"].sum().sort_values(ascending=False)
    du = d("units")
    ui.info_boxes([
        dict(icon="inventory_2", color="info", text="Sản phẩm bán ra", number=fmt_num(k["units"]),
             trend=(du[0], du[1]) if du and du[1] != "flat" else None, sub="so với kỳ trước" if du else "trong kỳ"),
        dict(icon="campaign", color="secondary", text="Chi phí quảng cáo", number=fmt_vnd(ka["spend"]),
             sub="Facebook, Google, TikTok Ads"),
        dict(icon="trending_up", color="success", text="MER toàn kênh", number=fmt_x(ka["mer"], 2),
             sub="Doanh thu thuần ÷ chi phí QC",
             help="Tính trên doanh thu của cả 4 kênh, không phụ thuộc bộ lọc kênh/danh mục."),
        dict(icon="location_on", color="primary", text="Tỉnh/thành có đơn", number=f"{len(prov)}/34",
             sub=f"Dẫn đầu: {prov.index[0]}" if len(prov) else ""),
    ])

    c1, c2 = st.columns([2.15, 1], gap="medium")
    with c1:
        with ui.card("trend", "Doanh thu thuần theo kênh", icon="show_chart", outline="primary", sub="triệu ₫"):
            grain = grain_picker("grain_overview")
            shown = [c for c in pl.CHANNEL_ORDER if not F.channels or c in F.channels]
            wide = mx.series_by(ok, "order_date", "amount", "channel", shown, F.period, grain, CHANNEL_LAST)
            if wide.empty:
                st.info(f"Khoảng thời gian chưa có {grain.lower()} nào trọn vẹn — hãy xem theo ngày.")
            else:
                plot(ch.line_chart(wide, CH_COLORS, T, y_title="triệu ₫", scale=1e6, suffix=" tr ₫", height=350,
                                   **trend_x(grain)), "ov_trend")
                if grain != "Ngày":
                    st.caption(f"Chỉ vẽ các {grain.lower()} trọn vẹn để không làm sai xu hướng.")
                tbl = (wide / 1e6).round(1)
                tbl.insert(0, "Kỳ", [x.strftime("%d/%m/%Y") for x in tbl.index])
                table_expander(tbl, {c: MONEY(f"{c} (tr ₫)", format="%.1f") for c in shown})
    with c2:
        with ui.card("insights", "Điểm nổi bật", icon="lightbulb", outline="warning"):
            ui.insights(mx.insights(lines, F.period))
            st.caption("Tự động tính lại theo bộ lọc đang chọn.")

    with ui.card("mix", "Cơ cấu doanh thu thuần theo kênh", icon="donut_small", pick="Bấm để lọc kênh"):
        ok_x = mx.success(sales_lines(exclude=("channel",)))
        by_ch = ok_x.groupby("channel", observed=True)["amount"].sum()
        items = [(c, float(by_ch.get(c, 0.0)), CH_COLORS[c]) for c in pl.CHANNEL_ORDER]
        plot_pick(ch.mix_bar(items, T, fmt_value=fmt_vnd, fmt_share=lambda s: fmt_pct(s, 0), sel=sel("channel")),
                  "xf_ov_mix", "channel")
        if F.channels:
            st.caption(f"Đang lọc {', '.join(F.channels)} — mọi biểu đồ khác trên trang chỉ tính kênh này. "
                       "Bấm lại vào phần đang chọn để xem tất cả kênh.")

    with ui.card("calendar", "Lịch doanh thu theo ngày", icon="calendar_month", outline="info",
                 sub="mỗi ô là một ngày · triệu ₫", pick="Bấm vào ngày để xem chi tiết"):
        daily = mx.daily_revenue(lines, F.period)
        hover = [f"<b>{mx.WEEKDAYS[d.weekday()]}, {d:%d/%m/%Y}</b><br>Doanh thu thuần: {fmt_vnd(r)}"
                 f"<br>Đơn thành công: {fmt_num(n)}" for d, r, n in zip(daily.index, daily["rev"], daily["orders"])]
        fig, n_weeks = ch.calendar_heatmap(daily, T, hover=hover, sel=sel_local("pick_day"))
        on_day = partial(on_pick_local, "xf_ov_calendar", "pick_day")
        if n_weeks >= 26:
            pick_chart(fig, "xf_ov_calendar", on_day)
        else:
            fig.update_layout(width=n_weeks * 34 + 150)
            pick_chart(fig, "xf_ov_calendar", on_day, width="content")
        day = pd.Timestamp(ss["pick_day"]) if ss.get("pick_day") else None
        if day is not None and day in daily.index:
            day_detail(lines, daily, day)
        else:
            top = daily["rev"].nlargest(3)
            st.caption("Ngày cao nhất: " + " · ".join(f"{d:%d/%m} ({fmt_vnd(v)})" for d, v in top.items() if v > 0)
                       + ". Màu càng đậm doanh thu càng cao; ô trống là ngày nằm ngoài khoảng chọn. "
                       "Bấm vào một ngày để xem kênh và sản phẩm của ngày đó.")
        tbl = daily.assign(rev=(daily["rev"] / 1e6).round(1)).reset_index(names="date")
        tbl.insert(1, "Thứ", [mx.WEEKDAYS[d.weekday()] for d in tbl["date"]])
        table_expander(tbl, {"date": st.column_config.DateColumn("Ngày", format="DD/MM/YYYY"),
                             "rev": MONEY("Doanh thu (tr ₫)", format="%.1f"),
                             "orders": MONEY("Đơn thành công", format="localized")})

    c5, c6 = st.columns([1, 1.1], gap="medium")
    with c5:
        with ui.card("bridge", "Từ giá niêm yết đến doanh thu thuần", icon="waterfall_chart", outline="danger"):
            b = mx.revenue_bridge(lines)
            steps = [("Giá trị niêm yết", b["gross"], "total", T["neutral"]),
                     ("Giảm giá, khuyến mãi", b["discount"], "minus", ch.SOFT_NEUTRAL),
                     ("Đơn hủy", b["cancelled"], "minus", STATUS_COLORS["Đã hủy"]),
                     ("Hoàn trả", b["returned"], "minus", STATUS_COLORS["Hoàn trả"])]
            if abs(b["other"]) >= 1:
                steps.append(("Trạng thái khác", b["other"], "minus", ch.SOFT_NEUTRAL))
            steps.append(("Doanh thu thuần", b["net"], "total", T["neutral"]))
            gross = b["gross"] or 1.0
            texts = [fmt_vnd(v) if kind == "total" else f"−{fmt_vnd(v)}" for _, v, kind, _ in steps]
            hover = [f"<b>{name}</b><br>{txt} · {fmt_pct(v / gross)} giá trị niêm yết"
                     for (name, v, _, _), txt in zip(steps, texts)]
            plot(ch.waterfall_h(steps, T, texts=texts, hover=hover), "ov_bridge")
            st.caption(f"Giá trị niêm yết = số lượng × giá niêm yết của mọi đơn đặt. Khách được giảm "
                       f"{fmt_pct(b['discount'] / gross)}; đơn hủy và hoàn trả lấy đi thêm "
                       f"{fmt_pct((b['cancelled'] + b['returned']) / gross)}.")
    with c6:
        growth, g_grain = mx.period_growth(lines, F.period)
        unit = "tháng" if g_grain == "Tháng" else "tuần"
        with ui.card("growth", f"Tăng trưởng so với {unit} trước", icon="trending_up", outline="primary",
                     sub="doanh thu thuần"):
            growth = growth.dropna(subset=["growth"])
            if g_grain is None or growth.empty:
                st.info("Cần ít nhất 3 tuần trọn vẹn để so sánh. Hãy chọn khoảng thời gian dài hơn.",
                        icon=":material/date_range:")
            else:
                def signed(v):
                    return f"{'+' if v >= 0 else '−'}{fmt_pct(abs(v), 0)}"
                one_year = growth.index.year.nunique() == 1
                labels = [(f"Thg {d.month}" if one_year else f"Thg {d.month}/{d:%y}") if g_grain == "Tháng"
                          else d.strftime("%d/%m") for d in growth.index]
                marked = {growth["growth"].idxmax(), growth["growth"].idxmin(), growth.index[-1]}
                texts = [signed(v) if d in marked else "" for d, v in growth["growth"].items()]
                name = (lambda d: f"Tháng {d:%m/%Y}") if g_grain == "Tháng" else (lambda d: f"Tuần từ {d:%d/%m/%Y}")
                hover = [f"<b>{name(d)}</b><br>Doanh thu: {fmt_vnd(r.rev)}<br>{unit.capitalize()} trước: "
                         f"{fmt_vnd(r.prev)}<br>Thay đổi: {signed(r.growth)}" for d, r in growth.iterrows()]
                plot(ch.diverging_columns(labels, growth["growth"].tolist(), T, texts=texts, hover=hover), "ov_growth")
                lo = growth["growth"].idxmin()
                worst = (f"Giảm sâu nhất: {name(lo).lower()} ({signed(growth.loc[lo, 'growth'])})."
                         if growth.loc[lo, "growth"] < 0 else f"Không có {unit} nào giảm so với {unit} trước.")
                st.caption(f"Xanh = tăng, đỏ = giảm so với {unit} liền trước; nhãn ở {unit} tăng mạnh nhất, giảm mạnh "
                           f"nhất và gần nhất. {worst}")

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        with ui.card("top_products", "Top 5 sản phẩm", icon="star", outline="success", pick="Bấm để lọc"):
            okp = mx.success(sales_lines(exclude=("product",)))
            full = okp.groupby("product_name")["amount"].sum().sort_values(ascending=False)
            total = float(full.sum()) or 1.0
            top = with_selected(full.head(5), full, F.products)
            plot_pick(ch.hbar(top.index.tolist(), top.tolist(), [fmt_vnd(v) for v in top], T, sel=sel("product"),
                              hover=[f"<b>{p}</b><br>{fmt_vnd(v)} · {fmt_pct(v / total)} doanh thu"
                                     for p, v in top.items()]), "xf_ov_products", "product")
            st.page_link(P_PRODUCTS, label="Xem phân tích sản phẩm", icon=":material/arrow_forward:")
    with c4:
        with ui.card("top_provinces", "Top 5 tỉnh/thành", icon="location_on", outline="info", pick="Bấm để lọc"):
            okv = mx.success(sales_lines(exclude=("province",)))
            full = (okv[okv["province"] != pl.UNKNOWN].groupby("province")["amount"].sum()
                    .sort_values(ascending=False))
            total = float(okv["amount"].sum()) or 1.0
            top = with_selected(full.head(5), full, F.provinces)
            plot_pick(ch.hbar(top.index.tolist(), top.tolist(), [fmt_vnd(v) for v in top], T, sel=sel("province"),
                              hover=[f"<b>{p}</b><br>{fmt_vnd(v)} · {fmt_pct(v / total)} doanh thu"
                                     for p, v in top.items()]), "xf_ov_provinces", "province")
            st.page_link(P_REGIONS, label="Mở bản đồ khu vực", icon=":material/arrow_forward:")


def day_detail(lines: pd.DataFrame, daily: pd.DataFrame, day: pd.Timestamp) -> None:
    """Chi tiết một ngày được bấm trên lịch: so với trung bình ngày trong kỳ, cơ cấu kênh và sản phẩm bán chạy."""
    dl = lines[lines["order_date"] == day]
    k = mx.order_kpis(dl)
    avg = float(daily["rev"].mean()) or float("nan")
    vs = k["net_revenue"] / avg - 1 if avg == avg else float("nan")
    head, btn = st.columns([5, 1], vertical_alignment="center")
    head.markdown(f"**{mx.WEEKDAYS[day.weekday()]}, {day:%d/%m/%Y}** · "
                  f"{'cao' if vs >= 0 else 'thấp'} hơn {fmt_pct(abs(vs), 0)} so với trung bình một ngày trong kỳ")
    btn.button("Bỏ chọn ngày", icon=":material/close:", on_click=clear_local, args=("pick_day",), type="tertiary",
               width="stretch")
    a, b = st.columns([1.1, 1], gap="medium")
    with a:
        ui.stat_row([("Doanh thu thuần", fmt_vnd(k["net_revenue"])), ("Đơn thành công", fmt_num(k["orders_ok"])),
                     ("Giá trị đơn TB", fmt_vnd(k["aov"])), ("Hủy + hoàn", fmt_pct(k["bad_rate"]))], cols=4)
        by = mx.success(dl).groupby("channel", observed=True)["amount"].sum()
        st.html(ch.segmented_bar([(c, float(by.get(c, 0.0)), CH_COLORS[c]) for c in pl.CHANNEL_ORDER], T,
                                 fmt_vnd, lambda s: fmt_pct(s, 0)))
    with b:
        top = mx.success(dl).groupby("product_name")["amount"].sum().nlargest(5)
        if len(top):
            plot(ch.hbar(top.index.tolist(), top.tolist(), [fmt_vnd(v) for v in top], T, height=36 * len(top) + 8,
                         hover=[f"<b>{p}</b><br>{fmt_vnd(v)}" for p, v in top.items()]), "ov_day_products")


# ============================================================================ TRANG: Kênh bán
def page_channels() -> None:
    lines = sales_lines()
    if lines.empty:
        return no_data()
    prev_lines = sales_lines(prev=True)
    sc = mx.channel_scorecard(lines, prev_lines)
    lead = sc["share"].idxmax()
    aov_top = sc["aov"].idxmax()
    sc_bad = (sc["cancel_rate"] + sc["return_rate"])
    bad_top = sc_bad.idxmax()
    if sc["growth"].notna().any():
        g_top = sc["growth"].idxmax()
        growth_box = dict(icon="rocket_launch", color="success", text="Tăng nhanh nhất", number=g_top,
                          sub=f"{'+' if sc.loc[g_top, 'growth'] >= 0 else ''}{fmt_pct(sc.loc[g_top, 'growth'])} so với kỳ trước")
    else:
        months = mx.complete_months(F.period)
        if len(months) >= 3:
            m = mx.series_by(mx.success(lines), "order_date", "amount", "channel", list(sc.index), F.period, "Tháng")
            ratio = (m.iloc[-1] / m.iloc[0].replace(0, float("nan"))).dropna()
            g_top = ratio.idxmax() if len(ratio) else lead
            growth_box = dict(icon="rocket_launch", color="success", text="Tăng nhanh nhất", number=g_top,
                              sub=f"T{months[-1]:%m} gấp {fmt_num(ratio.get(g_top, float('nan')), 1)} lần T{months[0]:%m}")
        else:
            growth_box = dict(icon="rocket_launch", color="success", text="Tăng nhanh nhất", number="–",
                              sub="Chọn khoảng ngắn hơn để so sánh")
    ui.info_boxes([
        dict(icon="storefront", color="primary", text="Kênh dẫn đầu", number=lead,
             sub=f"{fmt_pct(sc.loc[lead, 'share'], 0)} doanh thu thuần"),
        growth_box,
        dict(icon="sell", color="warning", text="Giá trị đơn cao nhất", number=aov_top,
             sub=f"{fmt_vnd(sc.loc[aov_top, 'aov'])} mỗi đơn"),
        dict(icon="report", color="danger", text="Hủy + hoàn cao nhất", number=bad_top,
             sub=f"{fmt_pct(sc_bad[bad_top])} đơn đặt"),
    ])

    with ui.card("scorecard", "Bảng hiệu quả theo kênh", icon="table_chart", outline="primary",
                 badge=F.period.label()):
        tbl = sc.reset_index().rename(columns={"channel": "Kênh"})
        cols = ["Kênh", "rev", "share", "orders_ok", "aov", "units_per_order", "cancel_rate", "return_rate"]
        if tbl["growth"].notna().any():
            cols.append("growth")
        st.dataframe(tbl[cols], hide_index=True, width="stretch", column_config={
            "rev": MONEY("Doanh thu thuần (₫)", format="localized"),
            "share": st.column_config.ProgressColumn("Tỷ trọng", min_value=0, max_value=1, format="percent"),
            "orders_ok": MONEY("Đơn thành công", format="localized"),
            "aov": MONEY("Giá trị đơn TB (₫)", format="localized"),
            "units_per_order": MONEY("SP / đơn", format="%.2f"),
            "cancel_rate": MONEY("Tỷ lệ hủy", format="percent"),
            "return_rate": MONEY("Tỷ lệ hoàn", format="percent"),
            "growth": MONEY("Tăng trưởng vs kỳ trước", format="percent"),
        })

    # Biểu đồ so sánh kênh là nơi bấm chọn kênh: luôn hiện đủ 4 kênh (bỏ qua bộ lọc kênh), kênh đang chọn tô đậm.
    lx = sales_lines(exclude=("channel",))
    scx = mx.channel_scorecard(lx)
    c1, c2 = st.columns([1.45, 1], gap="medium")
    grain = best_grain()
    with c1:
        with ui.card("share_time", "Tỷ trọng doanh thu theo kênh", icon="stacked_bar_chart",
                     sub=f"theo {grain.lower()}", pick="Bấm để lọc kênh"):
            share = mx.share_over_time(lx, F.period, "channel", list(scx.index), grain)
            if share.empty:
                st.info("Chưa đủ kỳ trọn vẹn để vẽ.")
            else:
                plot_pick(ch.share_columns(share, CH_COLORS, T, sel=sel("channel"), **trend_x(grain)),
                          "xf_ch_share", "channel")
    with c2:
        with ui.card("aov_box", "Phân bố giá trị đơn theo kênh", icon="candlestick_chart", sub="nghìn ₫",
                     pick="Bấm để lọc"):
            stats = mx.order_value_stats(lx, list(scx.index))
            if stats.empty:
                st.caption("Chưa đủ đơn để vẽ phân bố.")
            else:
                med_all = mx.overall_median_order(lx)
                hover = [f"<b>{c}</b> · {fmt_num(r.orders)} đơn<br>Trung vị: {fmt_vnd(r['median'])}"
                         f"<br>Trung bình (AOV): {fmt_vnd(r['mean'])}<br>50% đơn ở giữa: {fmt_vnd(r.q1)} – {fmt_vnd(r.q3)}"
                         f"<br>90% đơn: {fmt_vnd(r.p05)} – {fmt_vnd(r.p95)}" for c, r in stats.iterrows()]
                plot_pick(ch.box_h(stats, CH_COLORS, T, hover=hover, sel=sel("channel"),
                                   ref=(f"Trung vị chung {fmt_vnd(med_all)}", med_all)), "xf_ch_box", "channel")
                st.caption("Hộp = 50% đơn ở giữa, vạch trong hộp = trung vị, râu = 5%–95% số đơn, ◆ = giá trị đơn "
                           "trung bình (AOV). Trung bình cao hơn trung vị vì có ít đơn rất lớn.")
                tbl = (stats[["orders", "p05", "q1", "median", "q3", "p95", "mean"]] / [1, 1e3, 1e3, 1e3, 1e3, 1e3, 1e3])
                table_expander(tbl.round(0).reset_index(names="Kênh"), {
                    "orders": MONEY("Số đơn", format="localized"), "p05": MONEY("5% (ngh ₫)", format="localized"),
                    "q1": MONEY("25%", format="localized"), "median": MONEY("Trung vị", format="localized"),
                    "q3": MONEY("75%", format="localized"), "p95": MONEY("95%", format="localized"),
                    "mean": MONEY("Trung bình", format="localized")})

    c5, c6 = st.columns([1.45, 1], gap="medium")
    with c5:
        with ui.card("hour_profile", "Giờ mua sắm của từng kênh", icon="nightlife", sub="% số đơn của kênh"):
            prof = mx.hour_profile(lines, list(sc.index))
            plot(ch.hour_profile(prof, CH_COLORS, T), "ch_hour_profile")
            evening = prof.loc[19:23].sum()
            st.caption("Mỗi đường cộng lại 100%. Tỷ trọng đơn đặt 19h–23h: "
                       + " · ".join(f"{c} {fmt_pct(v / 100, 0)}" for c, v in evening.items()) + ".")
            table_expander(prof.round(1).reset_index(names="Giờ"),
                           {c: MONEY(c, format="%.1f%%") for c in prof.columns})
    with c6:
        with ui.card("basket", "Số sản phẩm trong mỗi đơn", icon="shopping_basket", sub="% đơn thành công",
                     pick="Bấm để lọc"):
            basket = mx.basket_size_share(lx, list(scx.index))
            plot_pick(ch.share_hbars(basket, dict(zip(mx.BASKET_LABELS, ch.ORDINAL_BLUE)), T, sel=sel("channel")),
                      "xf_ch_basket", "channel")
            multi = 1 - basket["1 sản phẩm"]
            if len(multi) > 1:
                st.caption(f"Đơn từ 2 sản phẩm trở lên: cao nhất ở {multi.idxmax()} ({fmt_pct(multi.max(), 0)}), "
                           f"thấp nhất ở {multi.idxmin()} ({fmt_pct(multi.min(), 0)}).")
            elif len(multi):
                st.caption(f"Đơn từ 2 sản phẩm trở lên chiếm {fmt_pct(multi.iloc[0], 0)} số đơn của {multi.index[0]}.")

    c3, c4 = st.columns([1.45, 1], gap="medium")
    with c3:
        with ui.card("hours", "Khung giờ đặt hàng", icon="schedule", sub="số đơn đặt"):
            z = mx.weekday_hour(lines)
            plot(ch.heatmap(z, T, hover="%{y}, %{x}: %{z} đơn", colorbar_title="Số đơn", height=300), "ch_hours")
            peak = z.stack().idxmax()
            st.caption(f"Cao điểm: {peak[0]}, khoảng {peak[1]} — các ngày sale đôi có thêm đỉnh lúc 0h.")
    with c4:
        with ui.card("bad", "Tỷ lệ hủy & hoàn theo kênh", icon="assignment_return", outline="danger",
                     pick="Bấm để lọc"):
            df = scx[["cancel_rate", "return_rate"]].rename(columns={"cancel_rate": "Đã hủy", "return_rate": "Hoàn trả"})
            plot_pick(ch.stacked_hbars(df, STATUS_COLORS, T, sel=sel("channel")), "xf_ch_bad", "channel")
            st.caption("Tính trên số đơn đặt của từng kênh trong khoảng chọn. Bấm vào một kênh để xem giờ đặt hàng, "
                       "bảng hiệu quả và các chỉ số của riêng kênh đó.")


# ============================================================================ TRANG: Sản phẩm
def page_products() -> None:
    lines = sales_lines()
    if lines.empty:
        return no_data()
    pt = mx.product_table(lines)
    ok = mx.success(lines)
    units = float(ok["quantity"].sum()) or float("nan")
    list_value = float((ok["quantity"] * ok["list_price"]).sum()) or float("nan")
    rev = float(ok["amount"].sum())
    ret_units = lines.loc[lines["status"] == "Hoàn trả", "quantity"].sum()
    ui.info_boxes([
        dict(icon="category", color="primary", text="Sản phẩm có bán", number=f"{len(pt)}/{len(PRODUCTS)}",
             sub=f"{len(pt['category'].unique())} danh mục"),
        dict(icon="inventory_2", color="info", text="Số lượng bán ra", number=fmt_num(units), sub="sản phẩm"),
        dict(icon="sell", color="warning", text="Giá bán trung bình", number=fmt_vnd(rev / units),
             sub=f"giảm {fmt_pct(1 - rev / list_value)} so với giá niêm yết"),
        dict(icon="undo", color="danger", text="Tỷ lệ hoàn trả", number=fmt_pct(ret_units / lines["quantity"].sum()),
             sub="theo số lượng sản phẩm"),
    ])

    # Danh mục / danh mục × kênh: bỏ qua bộ lọc danh mục (và sản phẩm — cấp con) để luôn hiện đủ danh mục bấm chọn.
    lc = sales_lines(exclude=("category", "product"))
    okc = mx.success(lc)
    rev_c = float(okc["amount"].sum()) or 1.0
    c1, c2 = st.columns([1, 1.15], gap="medium")
    with c1:
        with ui.card("cat", "Doanh thu thuần theo danh mục", icon="category", outline="primary", pick="Bấm để lọc"):
            cat = okc.groupby("category").agg(rev=("amount", "sum"), units=("quantity", "sum")).sort_values("rev", ascending=False)
            plot_pick(ch.hbar(cat.index.tolist(), cat["rev"].tolist(), [fmt_vnd(v) for v in cat["rev"]], T,
                              sel=sel("category"),
                              hover=[f"<b>{i}</b><br>{fmt_vnd(r)} · {fmt_pct(r / rev_c)} doanh thu<br>{fmt_num(u)} sản phẩm"
                                     for i, r, u in zip(cat.index, cat["rev"], cat["units"])]), "xf_pr_cat", "category")
    with c2:
        with ui.card("catmix", "Cơ cấu danh mục trong từng kênh", icon="grid_on", sub="% doanh thu của kênh",
                     pick="Bấm ô để lọc danh mục + kênh"):
            lcc = sales_lines(exclude=("category", "product", "channel"))
            share = mx.category_channel_share(lcc, CATEGORIES)
            rev_cc = (mx.success(lcc).pivot_table(index="category", columns="channel", values="amount", aggfunc="sum",
                                                  observed=True).reindex(index=share.index, columns=share.columns))
            text = share.map(lambda v: "" if pd.isna(v) else f"{v * 100:.0f}%")
            cell_hover = [[f"<b>{r} · {c}</b><br>{fmt_pct(share.loc[r, c])} doanh thu của {c}"
                           f"<br>{fmt_vnd(rev_cc.loc[r, c])}" if pd.notna(share.loc[r, c]) else f"{r} · {c}: chưa có đơn"
                           for c in share.columns] for r in share.index]
            pick_chart(ch.heatmap(share * 100, T, text=text, colorbar_title="%", height=60 + 46 * len(share),
                                  show_scale=False, sel=sel("category"), cell_hover=cell_hover,
                                  sel_rows=F.categories, sel_cols=F.channels),
                       "xf_pr_catmix", partial(on_pick_cell, "xf_pr_catmix", "category", "channel"))
            st.caption("Mỗi cột cộng lại 100%: cho biết mỗi kênh bán mạnh nhóm hàng nào. Bấm một ô để lọc cả trang "
                       "theo danh mục và kênh đó.")

    # Biểu đồ theo sản phẩm: bỏ qua bộ lọc sản phẩm để hiện đủ sản phẩm (vẫn theo danh mục, kênh, vùng đang chọn).
    lp = sales_lines(exclude=("product",))
    pt_x = mx.product_table(lp)
    c5, c6 = st.columns([1, 1.2], gap="medium")
    with c5:
        with ui.card("abc", "Mức độ tập trung doanh thu (ABC)", icon="stacked_line_chart", outline="info",
                     pick="Bấm để lọc"):
            conc = mx.concentration(lp)
            if len(conc) < 3:
                st.caption("Cần ít nhất 3 sản phẩm có doanh thu để phân nhóm.")
            else:
                names = {"A": "Nhóm A · 80% doanh thu đầu", "B": "Nhóm B · 15% tiếp theo", "C": "Nhóm C · phần còn lại"}
                hover = [f"<b>#{r.rank} · {r.name}</b><br>Doanh thu: {fmt_vnd(r.rev)} ({fmt_pct(r.share)})"
                         f"<br>Cộng dồn: {fmt_pct(r.cum)} doanh thu · nhóm {r.abc}" for r in conc.itertuples()]
                plot_pick(ch.concentration_curve(conc, T, class_colors=dict(zip("CBA", ch.ORDINAL_BLUE)),
                                                 class_names=names, hover=hover, sel=sel("product")),
                          "xf_pr_abc", "product")
                a = conc[conc["abc"] == "A"]
                st.caption(f"{len(a)}/{len(conc)} sản phẩm (nhóm A) tạo ra {fmt_pct(a['share'].sum(), 0)} doanh thu: "
                           "ưu tiên tồn kho và quảng cáo cho nhóm này; nhóm C nên xem lại giá hoặc gộp combo.")
                table_expander(conc[["rank", "name", "rev", "share", "cum", "abc"]], {
                    "rank": MONEY("Hạng", format="%d"), "name": "Sản phẩm",
                    "rev": MONEY("Doanh thu (₫)", format="localized"), "share": MONEY("Tỷ trọng", format="percent"),
                    "cum": MONEY("Cộng dồn", format="percent"), "abc": "Nhóm"})
    with c6:
        with ui.card("price_volume", "Giá bán và số lượng bán", icon="bubble_chart", sub="kích thước bóng = doanh thu",
                     pick="Bấm để lọc"):
            pv = pt_x.assign(price_k=pt_x["avg_price"] / 1e3).reset_index(drop=True)
            hover = [f"<b>{r.product_name}</b> · {r.category}<br>Giá bán TB: {fmt_vnd(r.avg_price)}"
                     f"<br>Số lượng: {fmt_num(r.units)}<br>Doanh thu: {fmt_vnd(r.rev)}" for r in pv.itertuples()]
            plot_pick(ch.bubble(pv, T, x="price_k", y="units", size="rev", hover=hover, label_col="product_name",
                                label_rows=pv["rev"].nlargest(3).index, x_title="Giá bán trung bình (nghìn ₫)",
                                y_title="Số lượng bán", sel=sel("product"), member_col="product_name"),
                      "xf_pr_bubble", "product")
            st.caption("Mỗi bóng là một sản phẩm; ghi tên 3 sản phẩm doanh thu cao nhất và sản phẩm đang chọn.")

    c3, c4 = st.columns([0.82, 1.45], gap="medium")
    with c3:
        with ui.card("top10", "Top 10 sản phẩm", icon="star", outline="success", pick="Bấm để lọc"):
            full = pt_x.set_index("product_name")
            top = full.loc[with_selected(full["rev"].head(10), full["rev"], F.products).index].reset_index()
            plot_pick(ch.hbar(top["product_name"].tolist(), top["rev"].tolist(), [fmt_vnd(v) for v in top["rev"]], T,
                              hover=[f"<b>{r.product_name}</b><br>{r.category}<br>{fmt_vnd(r.rev)} · {fmt_num(r.units)} sp"
                                     for r in top.itertuples()], headroom=1.5, sel=sel("product")),
                      "xf_pr_top", "product")
    with c4:
        focus = F.products
        with ui.card("pairs", "Thường được mua cùng " + (", ".join(focus) if focus else "nhau"), icon="join_inner",
                     outline="warning", sub="trong cùng một đơn"):
            pairs = mx.product_pairs(lp if focus else lines, focus=focus or None)
            if pairs.empty:
                st.caption("Chưa có đơn nhiều sản phẩm trong khoảng chọn." if not focus else
                           "Sản phẩm đang chọn chưa xuất hiện chung đơn với sản phẩm khác trong khoảng chọn.")
            else:
                st.dataframe(pairs, hide_index=True, width="stretch", height=36 * (len(pairs) + 1) + 3,
                             column_order=["a", "b", "orders", "share_of_a"],
                             column_config={
                                 "a": st.column_config.TextColumn("Sản phẩm A"),
                                 "b": st.column_config.TextColumn("Sản phẩm B"),
                                 "orders": st.column_config.ProgressColumn("Số đơn", min_value=0, width="small",
                                                                           max_value=int(pairs["orders"].max()), format="%d"),
                                 "share_of_a": MONEY("% đơn có A", format="percent", width="small"),
                             })
                st.caption("Gợi ý tạo combo hoặc bán kèm (cross-sell): ví dụ đặt B ở trang sản phẩm A. "
                           + ("Bấm lại sản phẩm đang chọn trên biểu đồ để xem mọi cặp." if focus else
                              "Bấm một sản phẩm trên biểu đồ để xem sản phẩm hay mua kèm với nó."))

    with ui.card("ptable", "Bảng chi tiết sản phẩm", icon="table_chart", badge=f"{len(pt)} sản phẩm"):
        st.dataframe(pt, hide_index=True, width="stretch", height=36 * (min(len(pt), 18) + 1) + 3,
                     column_order=["product_name", "category", "rev", "share", "units", "avg_price", "discount",
                                   "return_rate"],
                     column_config={
                         "product_name": st.column_config.TextColumn("Sản phẩm", width="medium"),
                         "category": "Danh mục",
                         "rev": MONEY("Doanh thu (₫)", format="localized"),
                         "share": st.column_config.ProgressColumn("Tỷ trọng", min_value=0,
                                                                  max_value=float(pt["share"].max() or 1), format="percent"),
                         "units": MONEY("Số lượng", format="localized"),
                         "avg_price": MONEY("Giá bán TB (₫)", format="localized"),
                         "discount": MONEY("Giảm giá TB", format="percent"),
                         "return_rate": MONEY("Hoàn trả", format="percent"),
                     })
        st.caption("Bấm vào tiêu đề cột để sắp xếp. Giảm giá TB = 1 − doanh thu ÷ (số lượng × giá niêm yết).")


# ============================================================================ TRANG: Khu vực
def page_regions() -> None:
    lines = sales_lines()
    context = sales_lines(with_province=False)        # bản đồ luôn hiện đủ các tỉnh để bấm chọn
    if context.empty:
        return no_data()
    ptab = mx.province_table(context)
    ok_ctx = mx.success(context)
    total_ctx = float(ok_ctx["amount"].sum()) or 1.0
    known = ptab[ptab["province"] != pl.UNKNOWN]
    reg = ok_ctx.groupby("region")["amount"].sum().drop(pl.UNKNOWN, errors="ignore").sort_values(ascending=False)
    big2 = known.loc[known["province"].isin(["TP. Hồ Chí Minh", "Hà Nội"]), "rev"].sum()
    ui.info_boxes([
        dict(icon="map", color="primary", text="Tỉnh/thành có đơn", number=f"{len(known)}/34",
             sub="đơn vị hành chính mới"),
        dict(icon="explore", color="info", text="Vùng dẫn đầu", number=reg.index[0] if len(reg) else "–",
             sub=f"{fmt_pct(reg.iloc[0] / total_ctx, 0)} doanh thu" if len(reg) else ""),
        dict(icon="location_city", color="success", text="Tỉnh/thành dẫn đầu",
             number=known.iloc[0]["province"] if len(known) else "–",
             sub=f"{fmt_pct(known.iloc[0]['share'], 0)} doanh thu" if len(known) else ""),
        dict(icon="travel_explore", color="warning", text="Ngoài HN & HCM", number=fmt_pct(1 - big2 / total_ctx, 0),
             sub="doanh thu tỉnh khác"),
    ])

    c1, c2 = st.columns([1.35, 1], gap="medium")
    with c1:
        with ui.card("map", "Bản đồ doanh thu theo tỉnh/thành", icon="map", outline="primary",
                     pick="Bấm vào tỉnh để lọc"):
            values = known.set_index("province")["rev"] / 1e6
            hover = {r.province: (f"<b>{r.province}</b> · {r.region}<br>Doanh thu: {fmt_vnd(r.rev)}"
                                  f"<br>Đơn thành công: {fmt_num(r.orders_ok)}<br>Tỷ trọng: {fmt_pct(r.share)}")
                     for r in known.itertuples()}
            plot_pick(ch.vn_map(GEO, values, hover, T, sel=sel("province")), "xf_vn_map", "province",
                      config=ch.MAP_CONFIG)
            if F.provinces:
                a, b = st.columns([2.3, 1], vertical_alignment="center")
                a.markdown(f"Đang lọc theo **{', '.join(F.provinces)}** — thẻ *Chi tiết* bên phải và các trang "
                           "Tổng quan, Kênh bán, Sản phẩm cũng áp dụng bộ lọc này.")
                b.button("Bỏ chọn tỉnh", icon=":material/close:", on_click=clear_province, width="stretch")
            else:
                st.caption("Màu đậm hơn = doanh thu cao hơn (thang log để các tỉnh nhỏ vẫn phân biệt được). "
                           "Bấm một tỉnh để lọc cả trang; bấm lại để bỏ chọn.")
            st.caption("Ranh giới 34 tỉnh/thành từ 2025 (gồm quần đảo Hoàng Sa, Trường Sa) ")
    with c2:
        with ui.card("prov_top", "Top 10 tỉnh/thành", icon="leaderboard", outline="success", pick="Bấm để lọc"):
            full = known.set_index("province")
            top = full.loc[with_selected(full["rev"].head(10), full["rev"], F.provinces).index].reset_index()
            plot_pick(ch.hbar(top["province"].tolist(), top["rev"].tolist(), [fmt_vnd(v) for v in top["rev"]], T,
                              sel=sel("province"),
                              hover=[f"<b>{r.province}</b> · {r.region}<br>{fmt_vnd(r.rev)} · {fmt_num(r.orders_ok)} đơn"
                                     for r in top.itertuples()]), "xf_rg_top", "province")
        if F.provinces:
            with ui.card("prov_detail", "Chi tiết: " + ", ".join(F.provinces), icon="pin_drop", outline="primary"):
                if lines.empty:
                    st.caption("Không có đơn phù hợp bộ lọc ở tỉnh/thành này.")
                else:
                    kk = mx.order_kpis(lines)
                    ui.stat_row([("Doanh thu thuần", fmt_vnd(kk["net_revenue"])), ("Đơn thành công", fmt_num(kk["orders_ok"])),
                                 ("Giá trị đơn TB", fmt_vnd(kk["aov"])), ("Tỷ trọng cả nước", fmt_pct(kk["net_revenue"] / total_ctx)),
                                 ("Tỷ lệ hủy + hoàn", fmt_pct(kk["bad_rate"])), ("Sản phẩm bán ra", fmt_num(kk["units"]))],
                                cols=2)
                    ok_sel = mx.success(lines)
                    by = ok_sel.groupby("channel", observed=True)["amount"].sum()
                    st.html(ch.segmented_bar([(c, float(by.get(c, 0.0)), CH_COLORS[c]) for c in pl.CHANNEL_ORDER], T,
                                             fmt_vnd, lambda s: fmt_pct(s, 0)))
                    top = ok_sel.groupby("product_name")["amount"].sum().nlargest(3)
                    st.markdown("**Bán chạy:** " + " · ".join(f"{n} ({fmt_vnd(v)})" for n, v in top.items()))
        else:
            with ui.card("region_mix", "Cơ cấu kênh trong từng vùng", icon="stacked_bar_chart", pick="Bấm để lọc vùng"):
                share = mx.region_channel_share(sales_lines(exclude=("region", "province")), REGIONS)
                plot_pick(ch.share_hbars(share, CH_COLORS, T, sel=sel("region")), "xf_rg_mix", "region")
                st.caption("Mỗi hàng cộng lại 100%: kênh nào mạnh ở vùng nào. Bấm một vùng để bản đồ và bảng chỉ "
                           "còn các tỉnh của vùng đó.")

    with ui.card("prov_table", "Bảng chi tiết 34 tỉnh/thành", icon="table_chart", badge=F.period.label()):
        st.dataframe(ptab, hide_index=True, width="stretch", height=36 * 12 + 3,
                     column_order=["province", "region", "rev", "share", "orders_ok", "aov", "bad_rate"],
                     column_config={
                         "province": "Tỉnh/thành", "region": "Vùng",
                         "rev": MONEY("Doanh thu (₫)", format="localized"),
                         "share": st.column_config.ProgressColumn("Tỷ trọng", min_value=0, max_value=float(ptab["share"].max() or 1),
                                                                  format="percent"),
                         "orders_ok": MONEY("Đơn thành công", format="localized"),
                         "aov": MONEY("Giá trị đơn TB (₫)", format="localized"),
                         "bad_rate": MONEY("Hủy + hoàn", format="percent"),
                     })


# ============================================================================ TRANG: Khách hàng
CUSTOMER_COLORS = {"Khách quay lại": ch.ORDINAL_BLUE[2], "Khách mới": ch.ORDINAL_BLUE[0],
                   "Không có mã khách": ch.SOFT_NEUTRAL}


def page_customers() -> None:
    hist = load_history(SIG, UPS)
    lines = sales_lines(source=hist)
    if lines.empty:
        return no_data()
    k = mx.customer_kpis(lines)
    if not k["customers"]:
        st.info("Các đơn trong khoảng chọn chưa có mã người mua (file export cũ không có cột người mua).",
                icon=":material/person_off:")
        return
    prev_lines = sales_lines(prev=True, source=hist)
    kp = mx.customer_kpis(prev_lines) if prev_lines is not None and len(prev_lines) else None
    kp = kp if kp and kp["customers"] else None

    def d(key, kind="pct", hib=True):
        return ui.delta_info(k[key], kp[key], kind, hib) if kp else None

    gap = k["gap_median"]
    ui.small_boxes([
        dict(value=fmt_num(k["customers"]), label="Khách mua thành công", icon="group", color="primary",
             foot=ui.delta_foot(d("customers"), f"{fmt_pct(k['repeat_share'], 0)} mua từ 2 đơn trở lên"),
             help="Đếm theo mã khách đã mã hóa của từng kênh: một người mua trên 2 sàn được tính là 2 khách."),
        dict(value=fmt_pct(k["returning_rev_share"]), label="Doanh thu từ khách quay lại", icon="autorenew",
             color="success", foot=ui.delta_foot(d("returning_rev_share", "pts"), "đơn thứ 2 trở đi của cùng khách"),
             help="Tính trên toàn bộ lịch sử: khách đã mua trước khoảng chọn rồi quay lại cũng là khách quay lại."),
        dict(value=fmt_num(k["orders_per_customer"], 2), label="Đơn mỗi khách", icon="repeat", color="warning",
             foot=ui.delta_foot(d("orders_per_customer"), f"{fmt_vnd(k['rev_per_customer'])} doanh thu mỗi khách")),
        dict(value=f"{fmt_num(gap)} ngày" if gap == gap else "–", label="Chu kỳ mua lại", icon="event_repeat",
             color="info", foot="trung vị số ngày giữa hai đơn liền nhau"),
    ])

    lx = sales_lines(exclude=("channel",), source=hist)        # biểu đồ so sánh kênh: đủ 4 kênh để bấm chọn
    grain = best_grain()
    c1, c2 = st.columns([1.45, 1], gap="medium")
    with c1:
        with ui.card("newret", "Doanh thu từ khách mới và khách quay lại", icon="stacked_bar_chart", outline="primary",
                     sub=f"theo {grain.lower()} · triệu ₫"):
            wide = mx.new_vs_returning(lines, F.period, grain)
            if wide.empty:
                st.info("Chưa đủ kỳ trọn vẹn để vẽ.")
            else:
                plot(ch.stacked_columns(wide, CUSTOMER_COLORS, T, y_title="triệu ₫", **trend_x(grain)), "cu_newret")
                share = (wide["Khách quay lại"] / wide.sum(axis=1).replace(0, float("nan"))).dropna()
                trend = (f"Tỷ trọng từ khách quay lại: {fmt_pct(share.iloc[0], 0)} ở kỳ đầu → {fmt_pct(share.iloc[-1], 0)} "
                         "ở kỳ gần nhất (khách tích lũy dần theo thời gian). ") if len(share) >= 2 else ""
                st.caption(trend + f"{fmt_pct(k['coverage'], 0)} doanh thu có mã người mua; phần còn lại là đơn qua "
                           "hotline hoặc khách vãng lai trên website.")
    with c2:
        with ui.card("repeat90", "Khách mới quay lại mua trong 90 ngày", icon="replay", outline="success",
                     pick="Bấm để lọc"):
            rw = mx.repeat_within(lx, hist, DATA_END, pl.CHANNEL_ORDER)
            if rw.empty or not rw["eligible"].sum():
                st.caption("Chưa có khách mua lần đầu đủ 90 ngày quan sát trong khoảng chọn.")
            else:
                total_rate = rw["repeaters"].sum() / rw["eligible"].sum()
                plot_pick(ch.hbar(rw.index.tolist(), (rw["rate"] * 100).tolist(), [fmt_pct(v, 0) for v in rw["rate"]], T,
                                  colors=[CH_COLORS[c] for c in rw.index], sel=sel("channel"),
                                  ref=("Chung", total_rate * 100, fmt_pct(total_rate, 0)),
                                  hover=[f"<b>{c}</b><br>{fmt_num(r.repeaters)}/{fmt_num(r.eligible)} khách mới mua "
                                         f"đơn thứ hai trong 90 ngày" for c, r in rw.iterrows()]),
                          "xf_cu_repeat", "channel")
                best, worst = rw["rate"].idxmax(), rw["rate"].idxmin()
                st.caption(f"Khách mới của {best} quay lại nhiều nhất ({fmt_pct(rw.loc[best, 'rate'], 0)}), {worst} thấp "
                           f"nhất ({fmt_pct(rw.loc[worst, 'rate'], 0)}). Chỉ tính khách có đơn đầu trong khoảng chọn và "
                           "cách ngày dữ liệu cuối ít nhất 90 ngày.")

    with ui.card("cohort", "Giữ chân khách theo tháng mua đầu (cohort)", icon="grid_on", outline="info",
                 sub="% khách có mua lại ở tháng thứ k"):
        rate, size = mx.cohort_retention(lines, hist, DATA_END)
        fig = ch.cohort_heatmap(rate, size, T, fmt_count=fmt_num) if len(rate) else None
        if fig is None:
            st.info("Cần khách mua lần đầu từ trước tháng trọn vẹn gần nhất để tính tỷ lệ giữ chân. "
                    "Hãy chọn khoảng thời gian dài hơn.", icon=":material/date_range:")
        else:
            plot(fig, "cu_cohort")
            st.caption("Mỗi hàng là nhóm khách mua lần đầu trong tháng đó; ô +k = % khách của nhóm có đơn thành công ở "
                       "tháng thứ k sau tháng mua đầu (đơn bất kỳ sản phẩm nào). Ô trống: chưa đủ thời gian quan sát. "
                       "Hàng Bình quân lấy trung bình theo số khách mỗi nhóm.")

    c3, c4 = st.columns([1, 1.25], gap="medium")
    with c3:
        with ui.card("gap", "Sau bao lâu khách mua lại", icon="timer", sub="số đơn quay lại"):
            gd = mx.gap_distribution(lines)
            if not gd["orders"].sum():
                st.caption("Chưa có đơn quay lại trong khoảng chọn.")
            else:
                last = int(gd["start"].iloc[-1])
                hover = [(f"Mua lại sau {a}–{a + mx.GAP_BIN - 1} ngày" if a < last else f"Mua lại sau ≥ {a} ngày")
                         + f": <b>{fmt_num(n)}</b> đơn" for a, n in zip(gd["start"], gd["orders"])]
                plot(ch.histogram_columns(gd["start"].tolist(), gd["orders"].tolist(), T, bin_width=mx.GAP_BIN,
                                          hover=hover, ref=(f"Trung vị {fmt_num(gap)} ngày", gap) if gap == gap else None,
                                          x_title="số ngày từ đơn trước của cùng khách", y_title="số đơn"), "cu_gap")
                early = gd.loc[gd["start"] < 42, "orders"].sum() / gd["orders"].sum()
                st.caption(f"{fmt_pct(early, 0)} đơn quay lại diễn ra trong 6 tuần sau đơn trước — khoảng thời gian nên "
                           "gửi nhắc mua lại hoặc ưu đãi đơn tiếp theo.")
    with c4:
        with ui.card("clv", "Doanh thu tích lũy mỗi khách sau lần mua đầu", icon="trending_up", outline="warning",
                     sub="nghìn ₫ mỗi khách", pick="Bấm để lọc"):
            clv = mx.clv_curve(lx, hist, DATA_END, pl.CHANNEL_ORDER)
            if clv.dropna(how="all").empty:
                st.caption("Chưa đủ khách (tối thiểu 30 khách mỗi kênh) để vẽ.")
            else:
                hover = {c: [f"<b>{c}</b> · {'tháng mua đầu' if m == 0 else f'sau {m} tháng'}<br>{fmt_vnd(v)} mỗi khách"
                             for m, v in clv[c].items()] for c in clv.columns}
                plot_pick(ch.point_lines(clv / 1e3, CH_COLORS, T, y_title="nghìn ₫ mỗi khách", hover=hover,
                                         tickvals=list(clv.index), ticktext=["Đầu"] + [f"+{m}" for m in clv.index[1:]],
                                         x_title="số tháng sau tháng mua đầu", sel=sel("channel")), "xf_cu_clv", "channel")
                end = clv.ffill().iloc[-1]
                st.caption(f"Sau {clv.index[-1]} tháng, mỗi khách mang lại {fmt_vnd(end.max())} ở {end.idxmax()} so với "
                           f"{fmt_vnd(end.min())} ở {end.idxmin()}. Dùng để đặt trần chi phí có được một khách mới theo kênh. "
                           "Mỗi điểm chỉ tính khách đã đủ số tháng quan sát.")

    rf = mx.rfm(lines, hist, F.period.end)
    summ = mx.segment_summary(rf)
    c5, c6 = st.columns([1, 1.25], gap="medium")
    with c5:
        with ui.card("rfm", "Nhóm khách hàng (RFM)", icon="diversity_3", outline="primary",
                     pick="Bấm để xem chi tiết"):
            labels = list(summ.index)
            pick_chart(ch.hbar(labels, summ["customers"].tolist(),
                               [f"{fmt_num(n)} · {fmt_pct(r, 0)} DT" for n, r in zip(summ["customers"], summ["rev_share"])],
                               T, sel=sel_local("pick_segment"), headroom=1.55,
                               hover=[f"<b>{s}</b><br>{fmt_num(r.customers)} khách ({fmt_pct(r.cust_share, 0)}) · "
                                      f"{fmt_pct(r.rev_share, 0)} doanh thu<br>{fmt_num(r.orders, 1)} đơn mỗi khách · lần mua "
                                      f"gần nhất cách {fmt_num(r.recency)} ngày (trung vị)" for s, r in summ.iterrows()]),
                       "xf_cu_rfm", partial(on_pick_local, "xf_cu_rfm", "pick_segment"))
            st.caption(f"Số khách và tỷ trọng doanh thu của từng nhóm, tính đến {F.period.end:%d/%m/%Y}: R = số ngày từ "
                       "lần mua gần nhất, F = số đơn, M = doanh thu.")
    with c6:
        seg = ss.get("pick_segment")
        if seg in mx.SEGMENT_NAMES and (rf["segment"] == seg).any():
            segment_detail(rf, seg, lines)
        else:
            with ui.card("seg_table", "Các nhóm khách và gợi ý hành động", icon="checklist"):
                rows = []
                for name, text in mx.SEGMENTS:
                    rule, _, action = text.partition(" · ")
                    r = summ.loc[name]
                    rows.append([f"<b>{html.escape(name)}</b><span class='sub'>{html.escape(rule)}</span>",
                                 fmt_num(r["customers"]), fmt_pct(r["rev_share"], 0),
                                 fmt_num(r["orders"], 1) if r["customers"] else "–",
                                 html.escape(action[:1].upper() + action[1:])])
                ui.table([("Nhóm", "text"), ("Số khách", "num"), ("% DT", "num"), ("Đơn/khách", "num"),
                          ("Gợi ý hành động", "text")], rows)
                st.caption("Bấm một nhóm ở biểu đồ bên trái để xem kênh và sản phẩm của nhóm đó.")


def segment_detail(rf: pd.DataFrame, seg: str, lines: pd.DataFrame) -> None:
    sub = rf[rf["segment"] == seg]
    with ui.card("seg_detail", f"Nhóm: {seg}", icon="person_search", outline="info"):
        head, btn = st.columns([4, 1.3], vertical_alignment="center")
        head.markdown(f"**Gợi ý:** {dict(mx.SEGMENTS)[seg]}")
        btn.button("Bỏ chọn nhóm", icon=":material/close:", on_click=clear_local, args=("pick_segment",),
                   type="tertiary", width="stretch")
        ui.stat_row([("Số khách", fmt_num(len(sub))), ("Doanh thu", fmt_vnd(sub["rev"].sum())),
                     ("Doanh thu mỗi khách", fmt_vnd(sub["rev"].mean())), ("Đơn mỗi khách", fmt_num(sub["orders"].mean(), 1)),
                     ("Mua gần nhất (trung vị)", f"{fmt_num(sub['recency'].median())} ngày trước"),
                     ("Khách đã mua ≥ 2 đơn", fmt_pct((sub["orders"] >= 2).mean(), 0))], cols=3)
        by = sub.groupby("channel", observed=True).size()
        st.html(ch.segmented_bar([(c, float(by.get(c, 0)), CH_COLORS[c]) for c in pl.CHANNEL_ORDER], T,
                                 lambda v: f"{fmt_num(v)} khách", lambda s: fmt_pct(s, 0)))
        ok = mx.success(lines)
        top = ok[ok["customer_id"].isin(sub.index)].groupby("product_name")["amount"].sum().nlargest(5)
        if len(top):
            st.caption("Sản phẩm nhóm này mua nhiều nhất trong khoảng chọn")
            plot(ch.hbar(top.index.tolist(), top.tolist(), [fmt_vnd(v) for v in top], T, height=36 * len(top) + 8,
                         hover=[f"<b>{p}</b><br>{fmt_vnd(v)}" for p, v in top.items()]), "cu_seg_products")


# ============================================================================ TRANG: Lợi nhuận
def page_profit() -> None:
    lines = sales_lines()
    if lines.empty:
        return no_data()
    fees = pl.fee_rates()
    lines_all = mx.filter_lines(orders, F.period)
    ads_all = mx.filter_ads(ads, F.period)
    cp = mx.channel_pnl(lines, lines_all, ads_all, fees)
    tot = mx.pnl_total(cp)
    totp = None
    if F.prev is not None and F.prev.start >= ads["date"].min():
        pl_prev = sales_lines(prev=True)
        if pl_prev is not None and len(pl_prev):
            totp = mx.pnl_total(mx.channel_pnl(pl_prev, mx.filter_lines(orders, F.prev), mx.filter_ads(ads, F.prev), fees))
    no_cost = float(mx.success(lines)["cost_price"].isna().mean())
    if no_cost > 0:
        st.warning(f"{fmt_pct(no_cost)} dòng đơn thuộc sản phẩm chưa có giá vốn trong `data/master/products.csv` "
                   "(cột cost_price) nên chưa tính được lợi nhuận đầy đủ.", icon=":material/warning:")

    def d(key, kind="pct", hib=True):
        return ui.delta_info(tot[key], totp[key], kind, hib) if totp else None

    rev = tot["rev"] or float("nan")
    ui.small_boxes([
        dict(value=fmt_vnd(tot["gross"]), label="Lợi nhuận gộp", icon="savings", color="primary",
             foot=ui.delta_foot(d("gross"), f"biên {fmt_pct(tot['gross_margin'])} · trước quảng cáo"),
             help="Doanh thu thuần − giá vốn − phí sàn, thanh toán, vận chuyển (theo biểu phí giả định)."),
        dict(value=fmt_vnd(tot["ads"]), label="Quảng cáo phân bổ", icon="campaign", color="warning",
             foot=ui.delta_foot(d("ads", hib=None), f"{fmt_pct(tot['ads'] / rev)} doanh thu thuần"),
             help="Chi phí quảng cáo gán theo kênh đích của chiến dịch; chiến dịch nhiều kênh chia theo tỷ trọng doanh thu."),
        dict(value=fmt_vnd(tot["contrib"]), label="Lãi sau quảng cáo", icon="account_balance_wallet",
             color="success" if tot["contrib"] >= 0 else "danger",
             foot=ui.delta_foot(d("contrib_margin", "pts"), f"biên {fmt_pct(tot['contrib_margin'])}")),
        dict(value=fmt_x(tot["poas"], 2), label="POAS", icon="query_stats", color="info",
             foot=ui.delta_foot(d("poas", "ratio"), "lãi gộp ÷ chi phí QC · hòa vốn 1x"),
             help="Profit on ad spend: mỗi 1 đồng quảng cáo tạo ra bao nhiêu đồng lợi nhuận gộp. Dưới 1x là lỗ."),
    ])

    lx = sales_lines(exclude=("channel",))
    cpx = mx.channel_pnl(lx, lines_all, ads_all, fees)
    c1, c2 = st.columns([1, 1.3], gap="medium")
    with c1:
        with ui.card("pnl_bridge", "Từ doanh thu thuần đến lãi sau quảng cáo", icon="waterfall_chart", outline="primary"):
            steps = [("Doanh thu thuần", tot["rev"], "total", T["neutral"]),
                     ("Giá vốn hàng bán", tot["cogs"], "minus", ch.COST_COLORS["Giá vốn"]),
                     ("Phí sàn & thanh toán", tot["fees"], "minus", ch.COST_COLORS["Phí sàn & thanh toán"]),
                     ("Lợi nhuận gộp", tot["gross"], "total", T["neutral"]),
                     ("Quảng cáo", tot["ads"], "minus", ch.COST_COLORS["Quảng cáo"]),
                     ("Lãi sau quảng cáo", tot["contrib"], "total", ch.PROFIT_COLOR if tot["contrib"] >= 0 else ch.LOSS_COLOR)]
            texts = [fmt_vnd(v).replace("-", "−") if kind == "total" else f"−{fmt_vnd(v)}" for _, v, kind, _ in steps]
            hover = [f"<b>{name}</b><br>{txt} · {fmt_pct(v / rev)} doanh thu thuần" for (name, v, _, _), txt in zip(steps, texts)]
            plot(ch.waterfall_h(steps, T, texts=texts, hover=hover), "pf_bridge")
            left = tot["contrib"] / rev * 1e5
            st.caption(f"Mỗi 100.000 ₫ doanh thu: giá vốn {fmt_num(tot['cogs'] / rev * 1e5)} ₫, phí sàn "
                       f"{fmt_num(tot['fees'] / rev * 1e5)} ₫, quảng cáo {fmt_num(tot['ads'] / rev * 1e5)} ₫, "
                       + (f"còn lại {fmt_num(left)} ₫." if left >= 0 else f"tức là lỗ {fmt_num(-left)} ₫."))
    with c2:
        with ui.card("pnl_channel", "Cấu trúc lãi/lỗ từng kênh", icon="stacked_bar_chart", sub="% doanh thu thuần",
                     pick="Bấm để lọc"):
            plot_pick(ch.pnl_structure(cpx, T, fmt_value=fmt_vnd, sel=sel("channel")), "xf_pf_channel", "channel")
            losers = [c for c in cpx.index if cpx.loc[c, "contrib"] < 0]
            st.caption("Giá vốn + phí + quảng cáo + lãi = 100% doanh thu. " +
                       (f"{', '.join(losers)} đang lỗ sau quảng cáo: chi phí vượt 100% doanh thu, phần đỏ là khoản lỗ."
                        if losers else "Mọi kênh đều có lãi sau quảng cáo."))

    c3, c4 = st.columns([1.3, 1], gap="medium")
    with c3:
        with ui.card("pnl_month", "Biên lãi sau quảng cáo theo tháng", icon="show_chart", outline="success",
                     sub="% doanh thu thuần", pick="Bấm để lọc"):
            mm = mx.monthly_contrib_margin(lx, lines_all, ads, fees, F.period, list(cpx.index))
            if len(mm) < 2:
                st.info("Cần ít nhất 2 tháng trọn vẹn để vẽ xu hướng.", icon=":material/date_range:")
            else:
                hover = {c: [f"<b>{c}</b> · tháng {m:%m/%Y}<br>Biên lãi sau quảng cáo: {fmt_pct(v)}" for m, v in mm[c].items()]
                         for c in mm.columns}
                plot_pick(ch.point_lines(mm * 100, CH_COLORS, T, y_title="% doanh thu", hover=hover, x_tickformat="%m/%Y",
                                         y_suffix="%", ref=("Hòa vốn", 0), sel=sel("channel")), "xf_pf_month", "channel")
                st.caption("Dưới 0% = quảng cáo phân bổ cho kênh lớn hơn lợi nhuận gộp của kênh trong tháng đó. "
                           "Tháng có sale lớn thường tăng doanh thu nhưng biên mỏng hơn vì giảm giá và quảng cáo dồn.")
    with c4:
        with ui.card("unit_econ", "Kinh tế trên mỗi đơn", icon="receipt_long", outline="warning", sub="₫ mỗi đơn"):
            ue = pd.DataFrame({"Kênh": cp.index, "aov": cp["rev"] / cp["orders"], "gross": cp["gross_per_order"],
                               "ads": cp["ads_per_order"], "contrib": cp["gross_per_order"] - cp["ads_per_order"]})
            st.dataframe(ue.round(0), hide_index=True, width="stretch", column_config={
                "aov": MONEY("Giá trị đơn", format="localized"), "gross": MONEY("Lãi gộp", format="localized"),
                "ads": MONEY("QC mỗi đơn", format="localized"), "contrib": MONEY("Lãi sau QC", format="localized")})
            neg = ue.loc[ue["contrib"] < 0, "Kênh"].tolist()
            st.caption("Hòa vốn khi chi phí quảng cáo mỗi đơn bằng lãi gộp mỗi đơn. " +
                       (f"{', '.join(neg)}: cần giảm chi phí quảng cáo mỗi đơn hoặc tăng giá trị đơn." if neg else
                        "Mọi kênh đang có lãi trên mỗi đơn."))

    c5, c6 = st.columns([1.3, 1], gap="medium")
    with c5:
        with ui.card("pf_products", "Doanh thu và biên lãi gộp theo sản phẩm", icon="bubble_chart", outline="info",
                     sub="kích thước bóng = lợi nhuận gộp", pick="Bấm để lọc"):
            mt = mx.margin_table(sales_lines(exclude=("product",)), fees, "product_name").reset_index()
            if mt.empty:
                st.caption("Chưa có sản phẩm trong khoảng chọn.")
            else:
                mt = mt.assign(rev_m=mt["rev"] / 1e6, margin_pct=mt["margin"] * 100)
                avg = float(mt["gross"].sum() / mt["rev"].sum())
                hover = [f"<b>{r.product_name}</b><br>Doanh thu: {fmt_vnd(r.rev)}<br>Giá vốn: {fmt_pct(r.cogs_share)} doanh thu"
                         f"<br>Lợi nhuận gộp: {fmt_vnd(r.gross)} · biên {fmt_pct(r.margin)}" for r in mt.itertuples()]
                labels = set(mt["gross"].nlargest(2).index) | set(mt["margin"].nsmallest(2).index)
                plot_pick(ch.bubble(mt, T, x="rev_m", y="margin_pct", size="gross", hover=hover, label_col="product_name",
                                    label_rows=labels, x_title="Doanh thu thuần (triệu ₫)", y_title="Biên lãi gộp",
                                    y_suffix="%", ref=(f"Biên chung {fmt_pct(avg, 0)}", avg * 100), y_floor=None,
                                    sel=sel("product"), member_col="product_name"), "xf_pf_products", "product")
                st.caption("Phải trên: bán nhiều và lãi cao — ưu tiên ngân sách quảng cáo. Phải dưới: bán nhiều nhưng biên "
                           "thấp — xem lại giá vốn, giá bán hoặc mức khuyến mãi.")
    with c6:
        with ui.card("pf_categories", "Biên lãi gộp theo danh mục", icon="category", outline="success",
                     pick="Bấm để lọc"):
            mc = mx.margin_table(sales_lines(exclude=("category", "product")), fees, "category")
            if mc.empty:
                st.caption("Chưa có dữ liệu.")
            else:
                overall = float(mc["gross"].sum() / mc["rev"].sum())
                plot_pick(ch.hbar(mc.index.tolist(), (mc["margin"] * 100).tolist(), [fmt_pct(v, 0) for v in mc["margin"]],
                                  T, ref=("Chung", overall * 100, fmt_pct(overall, 0)), sel=sel("category"),
                                  hover=[f"<b>{c}</b><br>Doanh thu {fmt_vnd(r.rev)} · lợi nhuận gộp {fmt_vnd(r.gross)}"
                                         f"<br>Giá vốn {fmt_pct(r.cogs_share)} doanh thu" for c, r in mc.iterrows()]),
                          "xf_pf_categories", "category")
                st.caption("Biên lãi gộp = (doanh thu − giá vốn − phí sàn) ÷ doanh thu, chưa trừ quảng cáo.")

    with ui.card("pnl_table", "Bảng lãi lỗ theo kênh", icon="table_chart", badge=F.period.label()):
        tbl = pd.concat([cp, pd.DataFrame([{**tot, "orders": tot["orders"]}], index=["Tổng"])])
        tbl = tbl.assign(fee_rate=tbl["fees"] / tbl["rev"]).reset_index(names="Kênh")
        money = ["rev", "cogs", "fees", "gross", "ads", "contrib"]
        tbl[money] = tbl[money].astype(float).round(0)
        st.dataframe(tbl, hide_index=True, width="stretch",
                     column_order=["Kênh", "rev", "cogs", "fees", "gross", "gross_margin", "ads", "contrib",
                                   "contrib_margin", "poas"],
                     column_config={
                         "rev": MONEY("Doanh thu thuần (₫)", format="localized"),
                         "cogs": MONEY("Giá vốn (₫)", format="localized"),
                         "fees": MONEY("Phí sàn (₫)", format="localized"),
                         "gross": MONEY("Lợi nhuận gộp (₫)", format="localized"),
                         "gross_margin": MONEY("Biên gộp", format="percent"),
                         "ads": MONEY("Quảng cáo (₫)", format="localized"),
                         "contrib": MONEY("Lãi sau QC (₫)", format="localized"),
                         "contrib_margin": MONEY("Biên sau QC", format="percent"),
                         "poas": MONEY("POAS", format="%.2fx"),
                     })
        st.caption("Giá vốn từ `data/master/products.csv`; phí sàn, thanh toán, vận chuyển theo "
                   "`data/master/channel_fees.csv` (số giả định — thay bằng biểu phí trong hợp đồng); quảng cáo gán theo "
                   "kênh đích của chiến dịch (`data/master/campaigns.csv`). Khi lọc danh mục/sản phẩm, quảng cáo của kênh "
                   "được chia theo tỷ trọng doanh thu của phần đang lọc.")
        with st.expander("Biểu phí theo kênh đang dùng", icon=":material/percent:"):
            st.dataframe(pl.load_fees(), hide_index=True, width="stretch", column_config={
                "kenh": "Kênh", "loai_phi": "Loại phí", "ty_le": MONEY("% doanh thu", format="percent"),
                "ghi_chu": "Ghi chú"})


# ============================================================================ TRANG: Quảng cáo
def page_ads() -> None:
    ads_p = mx.filter_ads(ads, F.period, F.platforms, F.campaigns)
    if ads_p.empty:
        return no_data()
    lines_all = mx.filter_lines(orders, F.period)
    net_all = mx.order_kpis(lines_all)["net_revenue"]
    spend_all = float(mx.filter_ads(ads, F.period)["spend"].sum())
    mer = net_all / spend_all if spend_all else float("nan")
    ka = mx.ads_kpis(ads_p, net_all)
    kpa = None
    if F.prev is not None and F.prev.start >= ads["date"].min():
        prev_ads = mx.filter_ads(ads, F.prev, F.platforms, F.campaigns)
        kpa = mx.ads_kpis(prev_ads, mx.order_kpis(mx.filter_lines(orders, F.prev))["net_revenue"]) if len(prev_ads) else None

    def d(key, kind="pct", hib=True):
        return ui.delta_info(ka[key], kpa[key], kind, hib) if kpa else None

    impressions = float(ads_p["impressions"].sum())
    conv = float(ads_p["conv_value"].sum())
    ui.small_boxes([
        dict(value=fmt_vnd(ka["spend"]), label="Chi phí quảng cáo", icon="campaign", color="primary",
             foot=ui.delta_foot(d("spend", hib=None), F.period.label())),
        dict(value=fmt_pct(ka["ctr"], 2), label="CTR", icon="ads_click", color="info",
             foot=ui.delta_foot(d("ctr", "pts"), "Lượt click ÷ lượt hiển thị")),
        dict(value=fmt_vnd(ka["cpc"], compact=False), label="CPC", icon="price_check", color="warning",
             foot=ui.delta_foot(d("cpc", hib=False), "Chi phí ÷ lượt click")),
        dict(value=fmt_x(ka["roas_platform"], 2), label="ROAS nền tảng", icon="query_stats", color="success",
             foot=ui.delta_foot(d("roas_platform", "ratio"), "Giá trị chuyển đổi ÷ chi phí")),
    ])
    ui.info_boxes([
        dict(icon="visibility", color="secondary", text="Lượt hiển thị", number=fmt_num(impressions)),
        dict(icon="touch_app", color="info", text="Lượt click", number=fmt_num(ka["clicks"])),
        dict(icon="shopping_bag", color="warning", text="Giá trị chuyển đổi", number=fmt_vnd(conv),
             sub="do nền tảng tự ghi nhận"),
        dict(icon="balance", color="success", text="MER toàn kênh", number=fmt_x(mer, 2),
             sub="doanh thu thực ÷ tổng chi phí QC",
             help="Không phụ thuộc bộ lọc nền tảng/chiến dịch."),
    ])

    c1, c2 = st.columns([1.6, 1], gap="medium")
    with c1:
        with ui.card("spend", "Chi phí quảng cáo theo nền tảng", icon="show_chart", outline="primary", sub="triệu ₫"):
            grain = "Tuần" if len(mx.complete_weeks(F.period)) >= 4 else "Ngày"
            shown = [p for p in pl.PLATFORM_ORDER if not F.platforms or p in F.platforms]
            wide = mx.series_by(ads_p, "date", "spend", "platform", shown, F.period, grain)
            plot(ch.line_chart(wide, PF_COLORS, T, y_title="triệu ₫", scale=1e6, suffix=" tr ₫", height=330,
                               x_hoverformat="Tuần từ %d/%m/%Y" if grain == "Tuần" else "%d/%m/%Y"), "ad_spend")
            st.caption(f"Tổng theo {grain.lower()}; đỉnh trùng các ngày sale đôi (3.3 … 11.11) và mùa Tết.")
    with c2:
        with ui.card("mer", "MER theo thời gian", icon="balance", outline="success"):
            g = "Tháng" if len(mx.complete_months(F.period)) >= 3 else "Tuần"
            rev = mx.series_by(mx.success(lines_all).assign(_g="MER"), "order_date", "amount", "_g", ["MER"], F.period, g)
            sp = mx.series_by(mx.filter_ads(ads, F.period).assign(_g="MER"), "date", "spend", "_g", ["MER"], F.period, g)
            if len(rev) >= 2:
                plot(ch.line_chart(rev / sp.replace(0, float("nan")), {"MER": T["neutral"]}, T, y_title="lần",
                                   value_fmt=",.2f", suffix="x", height=330, **trend_x(g)), "ad_mer")
                st.caption(f"Theo {g.lower()} trọn vẹn: doanh thu thuần toàn kênh ÷ chi phí quảng cáo.")
            else:
                st.info("Chưa đủ kỳ trọn vẹn để vẽ MER.")

    ads_pf = mx.filter_ads(ads, F.period)                       # nơi bấm chọn nền tảng: đủ 3 nền tảng
    ads_cp = mx.filter_ads(ads, F.period, F.platforms)          # nơi bấm chọn chiến dịch: đủ chiến dịch của nền tảng
    c3, c4 = st.columns([0.95, 1.8], gap="medium")
    with c3:
        with ui.card("roas", "ROAS theo nền tảng so với MER", icon="query_stats", outline="warning",
                     pick="Bấm để lọc"):
            g = ads_pf.groupby("platform", observed=True)[["spend", "conv_value"]].sum()
            g = g.reindex([p for p in pl.PLATFORM_ORDER if p in g.index])
            g["roas"] = g["conv_value"] / g["spend"]
            plot_pick(ch.hbar(g.index.tolist(), g["roas"].tolist(), [fmt_x(v, 2) for v in g["roas"]], T,
                              colors=[PF_COLORS[p] for p in g.index], ref=("MER toàn kênh", mer, fmt_x(mer, 2)),
                              inside=True, sel=sel("platform"),
                              hover=[f"<b>{p}</b><br>Chi phí {fmt_vnd(r.spend)}<br>Giá trị chuyển đổi {fmt_vnd(r.conv_value)}"
                                     for p, r in g.iterrows()]), "xf_ad_roas", "platform")
            st.caption("Các nền tảng thường cùng ghi nhận một đơn, nên tổng giá trị chuyển đổi có thể vượt doanh thu "
                       "thật. MER là thước đo đối chiếu.")
    with c4:
        with ui.card("camp", "Hiệu quả theo chiến dịch", icon="table_chart", badge=f"{ads_p['campaign'].nunique()} chiến dịch"):
            camp = (ads_p.groupby(["platform", "campaign"], observed=True)[["spend", "impressions", "clicks", "conv_value"]]
                    .sum().reset_index())
            camp["ctr"] = camp["clicks"] / camp["impressions"] * 100
            camp["cpc"] = (camp["spend"] / camp["clicks"]).round(0)
            camp["roas"] = camp["conv_value"] / camp["spend"]
            st.dataframe(camp.sort_values("spend", ascending=False), hide_index=True, width="stretch",
                         column_order=["platform", "campaign", "spend", "ctr", "cpc", "roas"],
                         column_config={
                             "platform": st.column_config.TextColumn("Nền tảng", width="small"),
                             "campaign": st.column_config.TextColumn("Chiến dịch", width="medium"),
                             "spend": MONEY("Chi phí (₫)", format="localized"),
                             "ctr": MONEY("CTR", format="%.2f%%", width="small"),
                             "cpc": MONEY("CPC (₫)", format="localized", width="small"),
                             "roas": MONEY("ROAS", format="%.2fx", width="small"),
                         })

    c5, c6 = st.columns([1.3, 1], gap="medium")
    with c5:
        with ui.card("camp_scatter", "Chi phí và ROAS theo chiến dịch", icon="scatter_plot", outline="info",
                     sub="kích thước bóng = giá trị chuyển đổi", pick="Bấm để lọc"):
            cs = (ads_cp.groupby(["platform", "campaign"], observed=True)[["spend", "clicks", "impressions", "conv_value"]]
                  .sum().reset_index())
            cs = cs.assign(spend_m=cs["spend"] / 1e6, roas=cs["conv_value"] / cs["spend"],
                           ctr=cs["clicks"] / cs["impressions"] * 100, cpc=(cs["spend"] / cs["clicks"]).round(0))
            hover = [f"<b>{r.campaign}</b> · {r.platform}<br>Chi phí: {fmt_vnd(r.spend)}<br>ROAS: {fmt_x(r.roas, 2)}"
                     f"<br>Giá trị chuyển đổi: {fmt_vnd(r.conv_value)}<br>CTR {fmt_num(r.ctr, 2)}% · CPC "
                     f"{fmt_vnd(r.cpc, compact=False)}" for r in cs.itertuples()]
            shown_pf = {p: PF_COLORS[p] for p in pl.PLATFORM_ORDER if p in set(cs["platform"])}
            plot_pick(ch.bubble(cs, T, x="spend_m", y="roas", size="conv_value", hover=hover, group="platform",
                                colors=shown_pf, label_col="campaign", label_rows=cs.index,
                                ref=(f"MER toàn kênh {fmt_x(mer, 2)}", mer), x_title="Chi phí (triệu ₫)",
                                y_title="ROAS nền tảng", y_tickformat=",.1f", y_suffix="x", height=400,
                                sel=sel("campaign"), member_col="campaign"), "xf_ad_scatter", "campaign")
            st.caption("Góc trên bên phải là chiến dịch vừa tiêu nhiều vừa hiệu quả; chiến dịch nằm dưới đường MER "
                       "cần xem lại trước khi tăng ngân sách.")
    with c6:
        g2 = "Tháng" if len(mx.complete_months(F.period)) >= 3 else ("Tuần" if len(mx.complete_weeks(F.period)) >= 2 else "Ngày")
        with ui.card("pf_share", "Cơ cấu chi phí theo nền tảng", icon="stacked_bar_chart", sub=f"theo {g2.lower()}",
                     pick="Bấm để lọc"):
            wide = mx.series_by(ads_pf, "date", "spend", "platform", list(pl.PLATFORM_ORDER), F.period, g2)
            share = wide.div(wide.sum(axis=1).replace(0, float("nan")), axis=0)
            if share.dropna(how="all").empty:
                st.info("Chưa đủ kỳ trọn vẹn để vẽ.")
            else:
                plot_pick(ch.share_columns(share, PF_COLORS, T, height=360, sel=sel("platform"), **trend_x(g2)),
                          "xf_ad_pf_share", "platform")
                st.caption("Mỗi cột cộng lại 100% chi phí quảng cáo của kỳ đó (đủ 3 nền tảng, nền tảng đang lọc tô đậm).")


# ============================================================================ TRANG: Chất lượng dữ liệu
def _issue_count(r: pl.DatasetResult, prefix: str) -> int:
    i = r.issues
    return int(i.loc[i["Vấn đề phát hiện"].str.startswith(prefix), "Số dòng/ô"].sum()) if len(i) else 0


def page_quality() -> None:
    s, issues = res.summary, res.issues
    boxes = [
        dict(value=fmt_num(s["n_files"]), label="File nguồn đã đọc", icon="folder_open", color="primary",
             foot="CSV & Excel, mọi sheet"),
        dict(value=fmt_num(s["n_raw_rows"]), label="Dòng dữ liệu thô", icon="dataset", color="info",
             foot="trước khi làm sạch"),
        dict(value=fmt_num(_issue_count(res, "Dòng trùng")), label="Dòng trùng đã loại", icon="content_copy",
             color="warning", foot=f"{fmt_num(_issue_count(res, 'Đơn test'))} đơn test cũng đã loại"),
        dict(value=fmt_num(s["n_lines"]), label="Dòng sạch sau hợp nhất", icon="task_alt", color="success",
             foot="1 dòng = 1 SKU trong 1 đơn"),
    ]
    upd = _issue_count(res, "Đơn xuất hiện lại")
    if upd:
        boxes[2]["foot"] = f"{fmt_num(upd)} đơn được cập nhật trạng thái"
    ui.small_boxes(boxes)

    with ui.card("flow", "Luồng xử lý dữ liệu", icon="account_tree", outline="primary"):
        ui.steps([("Đọc file", "CSV & Excel, mọi sheet; tự tìm dòng tiêu đề khi file có dòng thừa.", "primary"),
                  ("Nhận diện nguồn", "Dựa vào tập cột, không phụ thuộc tên file; cột đổi tên vẫn nhận ra.", "info"),
                  ("Chuẩn hóa", "Ngày giờ, số tiền, SKU, trạng thái đơn, tỉnh/thành (63 → 34).", "indigo"),
                  ("Khử trùng & cập nhật", "Trùng lặp giữ bản ghi từ file mới nhất; loại đơn test.", "warning"),
                  ("Hợp nhất", "Một bảng đơn hàng và một bảng quảng cáo cùng schema.", "success"),
                  ("Ghi nhật ký", "Mỗi vấn đề có số dòng và cách xử lý để đối soát.", "secondary")])

    with ui.card("issues", "Nhật ký làm sạch", icon="fact_check", badge=f"{len(issues)} mục"):
        st.dataframe(issues, hide_index=True, width="stretch", height=35 * (len(issues) + 1) + 3,
                     column_config={"Số dòng/ô": MONEY(format="localized", width="small"),
                                    "Nguồn": st.column_config.TextColumn(width="small")})

    with ui.card("sample", "Ví dụ dữ liệu trước / sau làm sạch", icon="compare_arrows", outline="info"):
        options = [c for c in pl.CHANNEL_ORDER if c in res.samples]
        if options:
            pick = st.segmented_control("Nguồn", options, default=options[0], required=True, key="sample_src",
                                        label_visibility="collapsed")
            before, after = res.samples[pick]
            st.caption("Dữ liệu gốc trong file export")
            st.dataframe(before.astype(str), hide_index=True, width="stretch")
            st.caption("Sau làm sạch")
            st.dataframe(after, hide_index=True, width="stretch", column_config={
                "order_id": "Mã đơn",
                "order_datetime": st.column_config.DatetimeColumn("Thời gian", format="DD/MM/YYYY HH:mm"),
                "sku": "SKU", "amount": MONEY("Thành tiền (₫)", format="localized"),
                "status": "Trạng thái", "province": "Tỉnh/thành"})

    with ui.card("files", "Danh sách file đã đọc", icon="folder_open", badge=f"{N_FILES} file"):
        st.dataframe(res.files, hide_index=True, width="stretch",
                     column_config={"Số dòng thô": MONEY(format="localized"),
                                    "Dòng tiêu đề": MONEY(format="%d")})


# ============================================================================ TRANG: Cập nhật dữ liệu
def page_update() -> None:
    c1, c2 = st.columns([1.25, 1], gap="medium")
    with c1:
        with ui.card("upload", "Cách 1 · Tải file mới lên tại đây", icon="cloud_upload", outline="primary"):
            st.caption("Dashboard tự nhận diện kênh theo cột, làm sạch và gộp với dữ liệu hiện có. "
                       "File chỉ dùng trong phiên làm việc này, không lưu lại trên máy chủ.")
            files = st.file_uploader("Chọn file CSV hoặc Excel", type=["csv", "xlsx"], accept_multiple_files=True,
                                     key=f"uploader_{ss.uploader_key}")
            fresh = {f.name: f.getvalue() for f in files or [] if ss.uploads.get(f.name) != f.getvalue()}
            if fresh:
                ss.uploads.update(fresh)
                st.rerun()
            b1, b2 = st.columns(2)
            b1.button("Thử với file mẫu 01–13/12/2026", icon=":material/play_arrow:", type="primary",
                      on_click=load_sample_updates, width="stretch",
                      help="Nạp 5 file mẫu (4 kênh + quảng cáo). File Shopee chồng lấn 5 ngày cuối tháng 11 "
                           "và mang trạng thái đơn đã cập nhật.")
            b2.button("Gỡ file đã tải lên", icon=":material/close:", on_click=clear_uploads, width="stretch",
                      disabled=not ss.uploads)
    with c2:
        with ui.card("folder", "Cách 2 · Thả file vào thư mục dữ liệu", icon="folder", outline="secondary"):
            st.markdown("1. Xuất file từ Seller Center / trang quản trị như thường lệ.\n"
                        "2. Chép vào thư mục `data/raw/` (giữ nguyên tên và định dạng gốc).\n"
                        "3. Bấm **Làm mới dữ liệu** ở thanh bên.\n\n"
                        "File chồng lấn ngày với file cũ không gây trùng: hệ thống giữ bản ghi từ file mới nhất.")

    if ss.uploads:
        base = load_dataset(SIG, ())
        up = res.files[res.files["File"].isin(ss.uploads)]
        bad = up[up["Nhận diện"].isin(["Không nhận diện được", "Lỗi đọc file"])]
        n_ok = len(up) - len(bad)
        dropped = _issue_count(res, "Dòng thiếu ngày") - _issue_count(base, "Dòng thiếu ngày")
        if n_ok:
            st.success("Đã cập nhật — mọi trang đang hiển thị dữ liệu gộp.", icon=":material/check_circle:")
        if len(bad):
            names = ", ".join(f"**{f}**" + (f" (sheet {s})" if s else "") for f, s in zip(bad["File"], bad["Sheet"]))
            st.warning(f"Chưa đưa vào dashboard: {names}. Cột trong file không khớp mẫu export của kênh nào. "
                       "Hãy kiểm tra file còn giữ nguyên dòng tiêu đề và tên cột như khi xuất từ Seller Center.",
                       icon=":material/warning:")
        if dropped > 0:
            st.warning(f"{fmt_num(dropped)} dòng trong file mới bị loại vì thiếu ngày, có SKU chưa có trong danh mục "
                       "sản phẩm hoặc số tiền lỗi. Sản phẩm mới cần được thêm vào `data/master/products.csv`; "
                       "chi tiết ở trang **Chất lượng dữ liệu**.", icon=":material/rule:")
    if ss.uploads and n_ok:
        ui.small_boxes([
            dict(value=fmt_num(n_ok), label="File/sheet đã nhận diện", icon="upload_file", color="primary",
                 foot=f"trên {fmt_num(len(up))} file/sheet vừa nạp"),
            dict(value=fmt_num(res.summary["n_orders"] - base.summary["n_orders"]), label="Đơn hàng mới",
                 icon="add_shopping_cart", color="success",
                 foot=f"{fmt_num(len(res.orders) - len(base.orders))} dòng sản phẩm mới"),
            dict(value=fmt_num(_issue_count(res, "Đơn xuất hiện lại") - _issue_count(base, "Đơn xuất hiện lại")),
                 label="Trạng thái đơn được cập nhật", icon="published_with_changes", color="warning",
                 foot="vd. Đang giao → Hoàn thành"),
            dict(value=f"{DATA_END:%d/%m/%Y}", label="Dữ liệu đến ngày", icon="event", color="info",
                 foot=f"trước đó {base.summary['date_max']:%d/%m/%Y}"),
        ])
    if ss.uploads:
        with ui.card("uploaded", "File vừa nạp", icon="description"):
            st.dataframe(up, hide_index=True, width="stretch", column_config={"Số dòng thô": MONEY(format="localized")})

    with ui.card("download", "Tải dữ liệu đã làm sạch", icon="download", outline="success"):
        st.caption("Dùng để đối soát, đưa sang Excel/Power BI hoặc lưu trữ. File Excel gồm 4 sheet: "
                   "đơn hàng, quảng cáo, nhật ký làm sạch, danh sách file nguồn.")
        d1, d2, _ = st.columns([1, 1, 1.4])
        d1.download_button("Excel (.xlsx)", data=partial(excel_export, SIG, UPS), icon=":material/download:",
                           file_name=f"du_lieu_sach_{DATA_END:%Y%m%d}.xlsx", width="stretch",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        d2.download_button("Đơn hàng (.csv)", data=partial(csv_export, SIG, UPS), icon=":material/download:",
                           file_name=f"don_hang_sach_{DATA_END:%Y%m%d}.csv", mime="text/csv", width="stretch")


# ============================================================================ TRANG: Hướng dẫn
GUIDE = """
#### Dashboard này làm gì
Gom file export **thô** từ nhiều kênh — mỗi kênh một kiểu cột, kiểu ngày, kiểu số tiền — thành một bộ dữ liệu
sạch, rồi trình bày thành các chỉ số dễ theo dõi. Không cần data platform riêng: chỉ cần thư mục chứa file.

#### Các trang
| Trang | Dùng để |
|---|---|
| Tổng quan | Chỉ số chính, xu hướng và cơ cấu theo kênh, nhận định tự động, lịch doanh thu theo ngày (bấm một ngày để xem chi tiết), từ giá niêm yết đến doanh thu thuần, tăng trưởng theo tháng |
| Kênh bán | Bảng hiệu quả từng kênh, tỷ trọng theo thời gian, phân bố giá trị đơn, giờ mua sắm, số sản phẩm mỗi đơn, hủy/hoàn |
| Sản phẩm | Danh mục, cơ cấu danh mục × kênh, phân nhóm ABC (Pareto), giá bán & số lượng, top sản phẩm, sản phẩm mua cùng nhau |
| Khu vực | Bản đồ 34 tỉnh/thành, top tỉnh, cơ cấu kênh theo vùng |
| Khách hàng | Khách mới / quay lại, tỷ lệ mua lại trong 90 ngày, giữ chân theo tháng mua đầu (cohort), chu kỳ mua lại, doanh thu tích lũy mỗi khách, nhóm khách RFM |
| Lợi nhuận | Lợi nhuận gộp, lãi sau quảng cáo, POAS; lãi/lỗ từng kênh, theo tháng, theo sản phẩm và danh mục |
| Quảng cáo | Chi phí, CTR, CPC, ROAS từng nền tảng/chiến dịch, chi phí & ROAS theo chiến dịch, đối chiếu MER |
| Chất lượng dữ liệu | Lỗi đã phát hiện trong file thô và cách xử lý |
| Cập nhật dữ liệu | Nạp file mới, xem thay đổi, tải bộ dữ liệu sạch |

#### Bộ lọc
Thanh bộ lọc nằm trên cùng mỗi trang phân tích và **được giữ nguyên khi chuyển trang**. Để trống = lấy tất cả.
Sản phẩm và tỉnh/thành nằm trong nút *Bộ lọc khác*. Khi chọn khoảng thời gian ngắn hơn toàn bộ dữ liệu,
các chỉ số hiện thêm mức thay đổi so với *kỳ trước* (khoảng liền trước, cùng số ngày).

#### Bấm vào biểu đồ để lọc (lọc chéo)
- Thẻ có nhãn **Bấm để lọc**: bấm vào một thanh, điểm, ô hay tỉnh trên bản đồ → **cả trang lọc theo phần tử đó**.
  Bấm lại đúng phần tử ấy để bỏ lọc.
- Lựa chọn được ghi vào thanh bộ lọc phía trên, nên giữ nguyên khi chuyển trang và bỏ được bằng **Đặt lại**.
- Biểu đồ được bấm vẫn hiện đủ các phần tử: phần đang chọn đậm, phần còn lại mờ đi để vẫn so sánh được.
- Ô trong bảng *Cơ cấu danh mục trong từng kênh* lọc cùng lúc theo danh mục và kênh.
- Lịch doanh thu theo ngày và nhóm khách RFM chỉ mở thẻ chi tiết ngay bên cạnh, không lọc các trang khác.

#### Định nghĩa chỉ số
| Chỉ số | Cách tính |
|---|---|
| Doanh thu thuần | Tiền hàng sau giảm giá của đơn *Hoàn thành* + *Đang xử lý* |
| Đơn thành công | Số đơn không bị hủy / hoàn trả |
| Giá trị đơn trung bình (AOV) | Doanh thu thuần ÷ đơn thành công |
| Tỷ lệ hủy + hoàn | Đơn hủy hoặc hoàn trả ÷ tổng đơn đặt |
| Giảm giá TB | 1 − doanh thu ÷ (số lượng × giá niêm yết) |
| ROAS nền tảng | Giá trị chuyển đổi nền tảng tự ghi nhận ÷ chi phí |
| MER | Doanh thu thuần cả 4 kênh ÷ tổng chi phí quảng cáo |
| Khách | Mã người mua đã mã hóa, đếm riêng từng kênh (một người mua ở 2 sàn = 2 khách) |
| Khách quay lại | Đơn thứ 2 trở đi của cùng một khách, tính trên toàn bộ lịch sử |
| Mua lại trong 90 ngày | Khách có đơn đầu trong khoảng chọn (cách ngày dữ liệu cuối ≥ 90 ngày) có đơn thứ hai trong 90 ngày |
| Giữ chân (cohort) | % khách mua lần đầu trong tháng có đơn ở tháng thứ k sau đó |
| Chu kỳ mua lại | Trung vị số ngày giữa hai đơn liền nhau của cùng khách |
| Lợi nhuận gộp | Doanh thu thuần − giá vốn − phí sàn & thanh toán |
| Lãi sau quảng cáo | Lợi nhuận gộp − chi phí quảng cáo phân bổ cho kênh |
| POAS | Lợi nhuận gộp ÷ chi phí quảng cáo (dưới 1x = lỗ sau quảng cáo) |

#### Cập nhật dữ liệu hằng tuần / hằng tháng
1. Xuất file từ từng kênh như thường lệ — **không cần sửa file**.
2. Chép vào `data/raw/` rồi bấm **Làm mới dữ liệu** (hoặc tải lên ở trang Cập nhật dữ liệu).
3. Kiểm tra trang **Chất lượng dữ liệu** nếu có cảnh báo mới (ví dụ SKU lạ chưa có trong danh mục).

#### Khi có thay đổi
- **Sản phẩm mới, giá vốn đổi** → sửa `data/master/products.csv` (cột `cost_price` là giá vốn).
- **Biểu phí sàn đổi** → sửa `data/master/channel_fees.csv` (tỷ lệ % doanh thu theo từng loại phí).
- **Chiến dịch quảng cáo mới** → thêm vào `data/master/campaigns.csv` kèm kênh đích (hoặc *Nhiều kênh*).
- **Tỉnh/thành viết kiểu mới** → thêm vào `data/master/provinces.csv` (tên cũ → tên mới → vùng).
- **Kênh mới hoặc kênh đổi định dạng export** → khai báo cột trong `ORDER_SOURCES` (`src/pipeline.py`).

#### Dữ liệu thuộc về ai
Toàn bộ dữ liệu nằm trong thư mục của bạn. Chạy trên máy nội bộ bằng `streamlit run app.py` thì dữ liệu
không rời khỏi máy; tài khoản, file nguồn và mã nguồn đều do bạn quản lý. Username/email người mua được
mã hóa một chiều ngay khi đọc file: dữ liệu sạch và file tải về chỉ còn mã khách (vd. `SP-3f9a2c1b7d0e`).
"""


def page_guide() -> None:
    c1, c2 = st.columns([2, 1], gap="medium")
    with c1:
        with ui.card("guide", "Hướng dẫn sử dụng", icon="menu_book", outline="primary"):
            st.markdown(GUIDE)
    with c2:
        with ui.card("about", "Về dự án", icon="info", outline="info"):
            st.markdown(
                "- **Công nghệ:** Python · pandas · Plotly · Streamlit\n"
                "- **Giao diện:** lấy cảm hứng từ AdminLTE (Bootstrap 5)\n"
                "- **Bản đồ:** ranh giới 34 tỉnh/thành từ 2025, nguồn GitHub *nguyenduy1133/Free-GIS-Data*\n"
                "- **Kiểm thử:** `pytest -q` — đối soát tổng tiền với file gốc, không trùng dòng, "
                "ngày kiểu Mỹ không bị đảo, tỉnh/thành quy về 34 đơn vị, không lưu mã người mua gốc, "
                "lãi lỗ khép kín, bấm biểu đồ đọc đúng phần tử\n"
                "- **Dữ liệu:** mô phỏng, chỉ dùng để minh họa")
        with ui.card("shortcuts", "Đi nhanh", icon="bolt"):
            st.page_link(P_REGIONS, label="Bản đồ khu vực", icon=":material/map:")
            st.page_link(P_PROFIT, label="Kênh nào thực sự có lời", icon=":material/savings:")
            st.page_link(P_CUSTOMERS, label="Khách quay lại và giữ chân", icon=":material/group:")
            st.page_link(P_UPDATE, label="Thử cập nhật dữ liệu", icon=":material/cloud_upload:")
            st.page_link(P_QUALITY, label="Xem nhật ký làm sạch", icon=":material/fact_check:")


# ============================================================================ điều hướng & khung trang
P_OVERVIEW = st.Page(page_overview, title="Tổng quan", icon=":material/dashboard:", url_path="tong-quan", default=True)
P_CHANNELS = st.Page(page_channels, title="Kênh bán", icon=":material/storefront:", url_path="kenh-ban")
P_PRODUCTS = st.Page(page_products, title="Sản phẩm", icon=":material/inventory_2:", url_path="san-pham")
P_REGIONS = st.Page(page_regions, title="Khu vực", icon=":material/map:", url_path="khu-vuc")
P_CUSTOMERS = st.Page(page_customers, title="Khách hàng", icon=":material/group:", url_path="khach-hang")
P_PROFIT = st.Page(page_profit, title="Lợi nhuận", icon=":material/savings:", url_path="loi-nhuan")
P_ADS = st.Page(page_ads, title="Quảng cáo", icon=":material/campaign:", url_path="quang-cao")
P_QUALITY = st.Page(page_quality, title="Chất lượng dữ liệu", icon=":material/fact_check:", url_path="chat-luong-du-lieu")
P_UPDATE = st.Page(page_update, title="Cập nhật dữ liệu", icon=":material/cloud_upload:", url_path="cap-nhat-du-lieu")
P_GUIDE = st.Page(page_guide, title="Hướng dẫn", icon=":material/menu_book:", url_path="huong-dan")

SALES_PAGES = {"Tổng quan", "Kênh bán", "Sản phẩm", "Khu vực", "Khách hàng", "Lợi nhuận"}
DESCRIPTIONS = {
    "Tổng quan": "Bức tranh chung về doanh thu, đơn hàng và quảng cáo của 4 kênh bán",
    "Kênh bán": "So sánh quy mô, giá trị đơn, giờ mua sắm và tỷ lệ hủy/hoàn giữa các kênh",
    "Sản phẩm": "Danh mục, nhóm sản phẩm chủ lực (ABC), giá bán và sản phẩm bán chạy",
    "Khu vực": "Doanh thu theo 34 tỉnh/thành mới — bấm vào bản đồ để lọc theo tỉnh",
    "Khách hàng": "Khách mới, khách quay lại, tỷ lệ giữ chân và nhóm khách RFM",
    "Lợi nhuận": "Lãi gộp và lãi sau quảng cáo theo kênh, tháng và sản phẩm",
    "Quảng cáo": "Chi phí và hiệu quả từng nền tảng, đối chiếu với doanh thu thực (MER)",
    "Chất lượng dữ liệu": "Các lỗi phát hiện trong file thô và cách hệ thống xử lý",
    "Cập nhật dữ liệu": "Nạp file mới, xem dữ liệu thay đổi và tải bộ dữ liệu đã làm sạch",
    "Hướng dẫn": "Cách đọc dashboard, định nghĩa chỉ số và quy trình cập nhật",
}

pg = st.navigation({"Phân tích": [P_OVERVIEW, P_CHANNELS, P_PRODUCTS, P_REGIONS, P_CUSTOMERS, P_PROFIT, P_ADS],
                    "Dữ liệu": [P_QUALITY, P_UPDATE, P_GUIDE]}, position="sidebar")

with st.sidebar:
    status = [f"Cập nhật đến **{DATA_END:%d/%m/%Y}**",
              f"**{N_FILES}** file nguồn · **{fmt_num(res.summary['n_lines'])}** dòng sạch"]
    if ss.uploads:
        status.append(f"Gồm **{len(ss.uploads)}** file vừa tải lên")
    ui.sidebar_status(status)
    st.button("Làm mới dữ liệu", icon=":material/refresh:", on_click=refresh_data, width="stretch",
              help="Đọc lại toàn bộ file trong thư mục data/raw — dùng sau khi thêm hoặc thay file.")
    ui.sidebar_foot(f"Thiết kế & phát triển: **{settings.AUTHOR}** · dữ liệu mô phỏng cho mục đích demo")

section = "Phân tích" if pg.title in SALES_PAGES | {"Quảng cáo"} else "Dữ liệu"
ui.content_header(pg.title, section, [
    (DESCRIPTIONS.get(pg.title, ""), "light"),
    (f"Dữ liệu {DATA_START:%d/%m/%Y} – {DATA_END:%d/%m/%Y}", "secondary"),
    ("Demo · dữ liệu mô phỏng", "warning"),
])
if ss.uploads and pg.title != "Cập nhật dữ liệu":
    st.info(f"Dashboard đang gồm cả {len(ss.uploads)} file vừa tải lên (chỉ trong phiên làm việc này).",
            icon=":material/upload_file:")

if pg.title in SALES_PAGES:
    filter_bar_sales()
elif pg.title == "Quảng cáo":
    filter_bar_ads()
F = current_filters()

pg.run()

footer_left = f"Bản quyền © {DATA_END:%Y} · Thiết kế & phát triển: **{settings.AUTHOR}**"
if settings.CONTACT:
    footer_left += f" · {settings.CONTACT}"
ui.footer(footer_left)
