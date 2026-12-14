"""
Dashboard Bán hàng & Marketing Đa kênh

Chạy local:   streamlit run app.py
Dữ liệu:      đặt file export (CSV/XLSX) vào data/raw/ rồi bấm "Làm mới dữ liệu"
"""
from __future__ import annotations

from functools import partial

import pandas as pd
import streamlit as st

import settings
from src import charts as ch
from src import metrics as mx
from src import pipeline as pl
from src.metrics import fmt_num, fmt_pct, fmt_vnd, fmt_x

st.set_page_config(page_title=settings.APP_TITLE, page_icon="📊", layout="wide")


# ============================================================================ dữ liệu & trạng thái
def raw_signature() -> tuple:
    """Dấu vân tay thư mục data/raw — đổi file là dashboard tự đọc lại."""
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


T = ch.TOKENS["dark" if st.context.theme.type == "dark" else "light"]
CH_COLORS, PF_COLORS = T["channel"], T["platform"]

SIG = raw_signature()
UPS = tuple(sorted(ss.uploads.items()))
res = load_dataset(SIG, UPS)
orders, ads = res.orders, res.ads
if orders.empty:
    st.error("Chưa có dữ liệu. Hãy đặt file export vào thư mục `data/raw/` rồi bấm **Làm mới dữ liệu**.")
    st.stop()

DATA_START, DATA_END = orders["order_date"].min(), orders["order_date"].max()
CATEGORIES = [c for c in pl.load_master()[0]["category"].drop_duplicates() if c in set(orders["category"])]
CHANNEL_LAST = mx.channel_last_dates(orders)


def table_expander(df: pd.DataFrame, column_config: dict | None = None, label: str = "Bảng số liệu") -> None:
    with st.expander(label, icon=":material/table:"):
        st.dataframe(df, hide_index=True, width="stretch", column_config=column_config)


def plot(fig, key: str) -> None:
    st.plotly_chart(fig, config=ch.PLOTLY_CONFIG, theme=None, key=key)


# ============================================================================ thanh bên: bộ lọc
with st.sidebar:
    st.markdown("### Bộ lọc")
    preset = st.segmented_control("Khoảng thời gian", ["Toàn bộ", "90 ngày", "30 ngày", "Tùy chọn"],
                                  default="Toàn bộ", required=True, key="preset")
    if preset == "90 ngày":
        period = mx.Period(DATA_END - pd.Timedelta(days=89), DATA_END)
    elif preset == "30 ngày":
        period = mx.Period(DATA_END - pd.Timedelta(days=29), DATA_END)
    elif preset == "Tùy chọn":
        picked = st.date_input("Từ ngày – đến ngày", value=(DATA_START.date(), DATA_END.date()),
                               min_value=DATA_START.date(), max_value=DATA_END.date(), format="DD/MM/YYYY")
        picked = picked if isinstance(picked, (list, tuple)) else (picked,)
        a = pd.Timestamp(picked[0]) if picked else DATA_START
        b = pd.Timestamp(picked[1]) if len(picked) > 1 else a
        period = mx.Period(a, b)
    else:
        period = mx.Period(DATA_START, DATA_END)
    period = mx.Period(max(period.start, DATA_START), min(period.end, DATA_END))

    channels = st.multiselect("Kênh bán", pl.CHANNEL_ORDER, default=pl.CHANNEL_ORDER, key="channels")
    categories = st.multiselect("Danh mục", CATEGORIES, default=CATEGORIES, key="categories")
    st.caption(f"Áp dụng cho tab Tổng quan và Quảng cáo  \n{period.label()} · {period.days} ngày")
    st.divider()
    st.button("Làm mới dữ liệu", icon=":material/refresh:", on_click=refresh_data, width="stretch",
              help="Đọc lại toàn bộ file trong thư mục data/raw — dùng sau khi thêm hoặc thay file.")
    st.caption(f"Dữ liệu {DATA_START:%d/%m/%Y} – {DATA_END:%d/%m/%Y}  \n"
               f"{res.summary['n_files']} file nguồn · {fmt_num(res.summary['n_lines'])} dòng sau làm sạch")


# ============================================================================ tiêu đề
st.title(settings.APP_TITLE)
st.caption(f"Hợp nhất {res.summary['n_files']} file export thô từ 4 kênh bán (Shopee, TikTok Shop, Lazada, Website) "
           f"và 3 nền tảng quảng cáo · dữ liệu {DATA_START:%d/%m/%Y} – {DATA_END:%d/%m/%Y} · "
           "Dự án demo, dữ liệu mô phỏng")
if ss.uploads:
    st.info(f"Dashboard đang gồm cả {len(ss.uploads)} file vừa tải lên (chỉ trong phiên làm việc này). "
            "Xem chi tiết ở tab **Cập nhật dữ liệu**.", icon=":material/upload_file:")

tab_sales, tab_ads, tab_quality, tab_update, tab_guide = st.tabs(
    ["Tổng quan bán hàng", "Hiệu quả quảng cáo", "Chất lượng dữ liệu", "Cập nhật dữ liệu", "Hướng dẫn"])


def kpi_row(tiles: list[dict]) -> None:
    for col, tile in zip(st.columns(len(tiles)), tiles):
        spark = tile.get("spark")
        spark = spark.dropna().tolist() if spark is not None and len(spark.dropna()) >= 2 else None
        col.metric(tile["label"], tile["value"], tile.get("delta"), delta_color=tile.get("delta_color", "normal"),
                   delta_arrow=tile.get("delta_arrow", "auto"), help=tile.get("help"), border=True,
                   chart_data=spark, chart_type="line")


# ============================================================================ TAB 1 — bán hàng
def render_sales() -> None:
    if not channels or not categories:
        st.info("Chọn ít nhất một kênh và một danh mục ở thanh bên để xem số liệu.")
        return
    lines = mx.filter_lines(orders, period, channels, categories)
    ok = mx.success(lines)
    k = mx.order_kpis(lines)
    prev = period.previous()
    kp = mx.order_kpis(mx.filter_lines(orders, prev, channels, categories)) if prev.start >= DATA_START else None
    wk = mx.weekly_kpis(lines, period)
    cmp_note = (f" So sánh với kỳ trước: {prev.label()}." if kp else
                " Chọn 30 hoặc 90 ngày để xem so sánh với kỳ trước.")

    def d(key, fn=mx.delta_pct):
        return fn(k[key], kp[key]) if kp else None

    kpi_row([
        dict(label="Doanh thu thuần", value=fmt_vnd(k["net_revenue"]), delta=d("net_revenue"),
             spark=wk.get("net_revenue"),
             help="Tiền hàng sau giảm giá của đơn Hoàn thành + Đang xử lý (không tính đơn hủy/hoàn). "
                  "Đường nhỏ: 12 tuần trọn vẹn gần nhất." + cmp_note),
        dict(label="Đơn thành công", value=fmt_num(k["orders_ok"]), delta=d("orders_ok"), spark=wk.get("orders_ok"),
             help="Số đơn không bị hủy hoặc hoàn trả." + cmp_note),
        dict(label="Giá trị đơn trung bình", value=fmt_vnd(k["aov"]), delta=d("aov"), spark=wk.get("aov"),
             help="Doanh thu thuần ÷ đơn thành công (AOV)." + cmp_note),
        dict(label="Sản phẩm bán ra", value=fmt_num(k["units"]), delta=d("units"), spark=wk.get("units"),
             help="Tổng số lượng sản phẩm trong các đơn thành công." + cmp_note),
        dict(label="Tỷ lệ hủy + hoàn", value=fmt_pct(k["bad_rate"]), delta=d("bad_rate", mx.delta_points),
             delta_color="inverse", spark=wk.get("bad_rate"),
             help="Đơn bị hủy hoặc hoàn trả ÷ tổng đơn đặt. Giảm là tốt." + cmp_note),
    ])
    if kp:
        st.caption(f"Mức thay đổi so với kỳ trước ({prev.label()}). Đường nhỏ: các tuần trọn vẹn gần nhất.")

    # ---- xu hướng + nhận định
    left, right = st.columns([2.25, 1], gap="large")
    with left:
        h1, h2 = st.columns([1.7, 1], vertical_alignment="bottom")
        h1.markdown("##### Doanh thu thuần theo kênh")
        grain = h2.segmented_control("Độ chi tiết", mx.GRAINS, default="Tuần", required=True, key="grain",
                                     label_visibility="collapsed")
        shown = [c for c in pl.CHANNEL_ORDER if c in channels]
        wide = mx.series_by(ok, "order_date", "amount", "channel", shown, period, grain, CHANNEL_LAST)
        if wide.empty:
            st.info(f"Khoảng thời gian đang chọn chưa có {grain.lower()} nào trọn vẹn — hãy chọn xem theo ngày.")
        else:
            fig = ch.line_chart(
                wide, CH_COLORS, T, y_title="triệu ₫", scale=1e6, suffix=" tr ₫",
                x_tickformat="%m/%Y" if grain == "Tháng" else "%d/%m",
                x_hoverformat={"Ngày": "%d/%m/%Y", "Tuần": "Tuần từ %d/%m/%Y", "Tháng": "Tháng %m/%Y"}[grain])
            plot(fig, "trend")
            if grain != "Ngày":
                periods = mx.periods_for(period, grain)
                last_end = periods[-1] + (pd.Timedelta(days=6) if grain == "Tuần" else pd.offsets.MonthEnd(0))
                if periods[0] > period.start or last_end < period.end:
                    st.caption(f"{grain} chưa đủ ngày ở đầu/cuối khoảng chọn được ẩn để không làm sai xu hướng.")
            tbl = (wide / 1e6).round(1)
            tbl.insert(0, "Kỳ", [x.strftime("%d/%m/%Y") for x in tbl.index])
            tbl["Tổng"] = tbl[shown].sum(axis=1, min_count=1).round(1)
            table_expander(tbl, {c: st.column_config.NumberColumn(f"{c} (tr ₫)", format="%.1f") for c in shown + ["Tổng"]})
    with right:
        st.markdown("##### Điểm nổi bật")
        notes = mx.insights(lines, period)
        with st.container(border=True):
            st.markdown("\n".join(f"- {n}" for n in notes) if notes else "Chưa đủ dữ liệu để rút ra nhận định.")
            st.caption("Tự động tính lại theo bộ lọc đang chọn.")

    # ---- cơ cấu theo kênh
    st.markdown("##### Cơ cấu doanh thu thuần theo kênh")
    by_ch = ok.groupby("channel", observed=True)["amount"].sum()
    items = [(c, float(by_ch.get(c, 0.0)), CH_COLORS[c]) for c in pl.CHANNEL_ORDER if c in channels]
    st.html(ch.segmented_bar(items, T, fmt_vnd, lambda s: fmt_pct(s, 0)))

    # ---- danh mục & sản phẩm
    total = float(ok["amount"].sum()) or 1.0
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("##### Doanh thu thuần theo danh mục")
        cat = ok.groupby("category").agg(rev=("amount", "sum"), units=("quantity", "sum")).sort_values("rev", ascending=False)
        plot(ch.hbar(cat.index.tolist(), cat["rev"].tolist(), [fmt_vnd(v) for v in cat["rev"]], T,
                     hover=[f"<b>{i}</b><br>{fmt_vnd(r)} · {fmt_pct(r / total)} doanh thu<br>{fmt_num(u)} sản phẩm"
                            for i, r, u in zip(cat.index, cat["rev"], cat["units"])]), "cat")
        table_expander(cat.reset_index().assign(share=lambda x: x["rev"] / total)[["category", "rev", "share", "units"]],
                       {"category": "Danh mục", "rev": st.column_config.NumberColumn("Doanh thu (₫)", format="localized"),
                        "share": st.column_config.NumberColumn("Tỷ trọng", format="percent"),
                        "units": st.column_config.NumberColumn("Sản phẩm", format="localized")})
    with c2:
        st.markdown("##### Top 10 sản phẩm")
        prod = (ok.groupby(["product_name", "category"]).agg(rev=("amount", "sum"), units=("quantity", "sum"))
                .reset_index().nlargest(10, "rev"))
        plot(ch.hbar(prod["product_name"].tolist(), prod["rev"].tolist(), [fmt_vnd(v) for v in prod["rev"]], T,
                     hover=[f"<b>{p}</b><br>{c}<br>{fmt_vnd(r)} · {fmt_num(u)} sản phẩm"
                            for p, c, r, u in zip(prod["product_name"], prod["category"], prod["rev"], prod["units"])]),
             "products")
        table_expander(prod, {"product_name": "Sản phẩm", "category": "Danh mục",
                              "rev": st.column_config.NumberColumn("Doanh thu (₫)", format="localized"),
                              "units": st.column_config.NumberColumn("Sản phẩm", format="localized")})

    # ---- địa lý & chất lượng đơn
    c3, c4 = st.columns(2, gap="large")
    with c3:
        st.markdown("##### Top 10 tỉnh/thành theo doanh thu")
        known = ok[ok["province"] != pl.UNKNOWN]
        prov = (known.groupby(["province", "region"]).agg(rev=("amount", "sum"), n=("order_id", "nunique"))
                .reset_index().nlargest(10, "rev"))
        plot(ch.hbar(prov["province"].tolist(), prov["rev"].tolist(), [fmt_vnd(v) for v in prov["rev"]], T,
                     hover=[f"<b>{p}</b> · {r}<br>{fmt_vnd(v)} · {fmt_num(n)} đơn"
                            for p, r, v, n in zip(prov["province"], prov["region"], prov["rev"], prov["n"])]), "prov")
        reg = ok.groupby("region")["amount"].sum().sort_values(ascending=False)
        st.caption("Theo vùng: " + " · ".join(f"{r} {fmt_pct(v / total, 0)}" for r, v in reg.items() if r != pl.UNKNOWN)
                   + " · tỉnh/thành theo đơn vị hành chính mới (34 tỉnh/thành).")
        table_expander(prov, {"province": "Tỉnh/thành", "region": "Vùng",
                              "rev": st.column_config.NumberColumn("Doanh thu (₫)", format="localized"),
                              "n": st.column_config.NumberColumn("Số đơn", format="localized")})
    with c4:
        st.markdown("##### Tỷ lệ hủy + hoàn theo kênh")
        allo = mx.order_level(lines)
        rate = (allo.assign(cancel=allo["status"].eq("Đã hủy"), ret=allo["status"].eq("Hoàn trả"))
                .groupby("channel", observed=True).agg(n=("order_id", "size"), cancel=("cancel", "mean"), ret=("ret", "mean")))
        rate = rate.reindex([c for c in pl.CHANNEL_ORDER if c in rate.index])
        rate["bad"] = rate["cancel"] + rate["ret"]
        plot(ch.hbar(rate.index.tolist(), rate["bad"].tolist(), [fmt_pct(v) for v in rate["bad"]], T,
                     colors=[CH_COLORS[c] for c in rate.index],
                     hover=[f"<b>{c}</b><br>Hủy {fmt_pct(r.cancel)} · Hoàn {fmt_pct(r.ret)}<br>{fmt_num(r.n)} đơn đặt"
                            for c, r in rate.iterrows()]), "bad")
        st.caption("Tính trên số đơn đặt của từng kênh trong khoảng chọn.")
        table_expander(rate.reset_index()[["channel", "n", "cancel", "ret", "bad"]],
                       {"channel": "Kênh", "n": st.column_config.NumberColumn("Đơn đặt", format="localized"),
                        "cancel": st.column_config.NumberColumn("Hủy", format="percent"),
                        "ret": st.column_config.NumberColumn("Hoàn trả", format="percent"),
                        "bad": st.column_config.NumberColumn("Hủy + hoàn", format="percent")})


# ============================================================================ TAB 2 — quảng cáo
def render_ads() -> None:
    ads_p = mx.filter_ads(ads, period)
    if ads_p.empty:
        st.info("Không có dữ liệu quảng cáo trong khoảng thời gian đang chọn.")
        return
    lines_all = mx.filter_lines(orders, period)          # MER luôn tính trên doanh thu toàn kênh
    ka = mx.ads_kpis(ads_p, mx.order_kpis(lines_all)["net_revenue"])
    prev = period.previous()
    kpa = (mx.ads_kpis(mx.filter_ads(ads, prev), mx.order_kpis(mx.filter_lines(orders, prev))["net_revenue"])
           if prev.start >= ads["date"].min() else None)
    wa = mx.weekly_ads(ads_p, lines_all, period)

    def d(key, fn=mx.delta_pct):
        return fn(ka[key], kpa[key]) if kpa else None

    kpi_row([
        dict(label="Chi phí quảng cáo", value=fmt_vnd(ka["spend"]), delta=d("spend"), delta_color="off",
             spark=wa.get("spend"), help="Tổng chi phí trên Facebook, Google và TikTok Ads."),
        dict(label="CTR", value=fmt_pct(ka["ctr"], 2), delta=d("ctr", mx.delta_points), spark=wa.get("ctr"),
             help=f"Lượt click ÷ lượt hiển thị. Tổng {fmt_num(ka['clicks'])} lượt click."),
        dict(label="CPC", value=fmt_vnd(ka["cpc"], compact=False), delta=d("cpc"), delta_color="inverse",
             spark=wa.get("cpc"), help="Chi phí trung bình cho một lượt click. Giảm là tốt."),
        dict(label="ROAS nền tảng", value=fmt_x(ka["roas_platform"], 2), delta=d("roas_platform", mx.delta_ratio),
             spark=wa.get("roas_platform"), help="Giá trị chuyển đổi do các nền tảng tự ghi nhận ÷ chi phí quảng cáo."),
        dict(label="MER toàn kênh", value=fmt_x(ka["mer"], 2), delta=d("mer", mx.delta_ratio), spark=wa.get("mer"),
             help="Doanh thu thuần thực tế của cả 4 kênh ÷ tổng chi phí quảng cáo — không phụ thuộc bộ lọc kênh/danh mục."),
    ])
    if kpa:
        st.caption(f"Mức thay đổi so với kỳ trước ({prev.label()}). Đường nhỏ: các tuần trọn vẹn gần nhất.")

    c1, c2 = st.columns([1.6, 1], gap="large")
    with c1:
        st.markdown("##### Chi phí quảng cáo theo nền tảng")
        grain = "Tuần" if len(mx.complete_weeks(period)) >= 4 else "Ngày"
        wide = mx.series_by(ads_p, "date", "spend", "platform", pl.PLATFORM_ORDER, period, grain)
        plot(ch.line_chart(wide, PF_COLORS, T, y_title="triệu ₫", scale=1e6, suffix=" tr ₫", height=340,
                           x_hoverformat="Tuần từ %d/%m/%Y" if grain == "Tuần" else "%d/%m/%Y"), "spend")
        st.caption(f"Tổng theo {grain.lower()}; cao điểm trùng các ngày sale đôi (3.3 … 11.11) và Tết.")
    with c2:
        render_mer(lines_all, ads_p)

    c3, c4 = st.columns([1, 1.6], gap="large")
    with c3:
        st.markdown("##### ROAS theo nền tảng so với MER")
        g = ads_p.groupby("platform", observed=True)[["spend", "conv_value"]].sum().reindex(pl.PLATFORM_ORDER)
        g["roas"] = g["conv_value"] / g["spend"]
        plot(ch.hbar(g.index.tolist(), g["roas"].tolist(), [fmt_x(v, 2) for v in g["roas"]], T,
                     colors=[PF_COLORS[p] for p in g.index], ref=("MER toàn kênh", ka["mer"], fmt_x(ka["mer"], 2)),
                     inside=True,
                     hover=[f"<b>{p}</b><br>Chi phí {fmt_vnd(r.spend)}<br>Giá trị chuyển đổi {fmt_vnd(r.conv_value)}"
                            for p, r in g.iterrows()]), "roas")
        st.caption("Tổng giá trị chuyển đổi các nền tảng tự báo cáo thường lớn hơn doanh thu thật do một đơn "
                   "được nhiều nền tảng cùng ghi nhận. MER là thước đo đối chiếu với doanh thu thực.")
    with c4:
        st.markdown("##### Hiệu quả theo chiến dịch")
        camp = (ads_p.groupby(["platform", "campaign"], observed=True)[["spend", "impressions", "clicks", "conv_value"]]
                .sum().reset_index())
        camp["ctr"] = camp["clicks"] / camp["impressions"] * 100
        camp["cpc"] = (camp["spend"] / camp["clicks"]).round(0)
        camp["roas"] = camp["conv_value"] / camp["spend"]
        st.dataframe(
            camp.sort_values("spend", ascending=False), hide_index=True, width="stretch",
            column_order=["platform", "campaign", "spend", "ctr", "cpc", "roas"],
            column_config={
                "platform": "Nền tảng", "campaign": "Chiến dịch",
                "spend": st.column_config.NumberColumn("Chi phí (₫)", format="localized"),
                "ctr": st.column_config.NumberColumn("CTR", format="%.2f%%", width="small"),
                "cpc": st.column_config.NumberColumn("CPC (₫)", format="localized", width="small"),
                "roas": st.column_config.NumberColumn("ROAS", format="%.2fx", width="small"),
            })


def render_mer(lines_all: pd.DataFrame, ads_p: pd.DataFrame) -> None:
    grain = "Tháng" if len(mx.complete_months(period)) >= 3 else "Tuần"
    st.markdown(f"##### MER theo {grain.lower()}")
    rev = mx.series_by(mx.success(lines_all).assign(_g="MER"), "order_date", "amount", "_g", ["MER"], period, grain)
    spend = mx.series_by(ads_p.assign(_g="MER"), "date", "spend", "_g", ["MER"], period, grain)
    if len(rev) < 2:
        st.info("Chưa đủ kỳ trọn vẹn để vẽ MER.")
        return
    mer = rev / spend.replace(0, float("nan"))
    plot(ch.line_chart(mer, {"MER": T["neutral"]}, T, y_title="lần", value_fmt=",.2f", suffix="x",
                       y_tickformat=",.0f", height=340,
                       x_tickformat="%m/%Y" if grain == "Tháng" else "%d/%m",
                       x_hoverformat="Tháng %m/%Y" if grain == "Tháng" else "Tuần từ %d/%m/%Y"), "mer")
    st.caption("Doanh thu thuần toàn kênh ÷ chi phí quảng cáo, theo từng kỳ trọn vẹn.")


# ============================================================================ TAB 3 — chất lượng dữ liệu
def render_quality() -> None:
    s, issues = res.summary, res.issues

    def count(prefix: str) -> int:
        return int(issues.loc[issues["Vấn đề phát hiện"].str.startswith(prefix), "Số dòng/ô"].sum()) if len(issues) else 0

    tiles = [
        dict(label="File nguồn", value=fmt_num(s["n_files"]), help="Mỗi file có thể gồm nhiều sheet."),
        dict(label="Dòng thô", value=fmt_num(s["n_raw_rows"]), help="Tổng số dòng trong mọi file/sheet."),
        dict(label="Dòng trùng đã loại", value=fmt_num(count("Dòng trùng"))),
        dict(label="Đơn test đã loại", value=fmt_num(count("Đơn test"))),
        dict(label="Dòng sạch", value=fmt_num(s["n_lines"]),
             help="Một dòng = một SKU trong một đơn hàng, đã chuẩn hóa về cùng schema."),
    ]
    upd = count("Đơn xuất hiện lại")
    if upd:
        tiles.insert(4, dict(label="Trạng thái mới", value=fmt_num(upd),
                             help="Đơn đã có trong file cũ, xuất hiện lại trong file mới với trạng thái khác."))
    kpi_row(tiles)

    st.markdown("##### Luồng xử lý")
    steps = [("Đọc file", "CSV & Excel, mọi sheet; tự tìm dòng tiêu đề khi file có dòng thừa phía trên."),
             ("Nhận diện nguồn", "Dựa vào tập cột, không phụ thuộc tên file; cột đổi tên vẫn nhận ra."),
             ("Chuẩn hóa", "Ngày giờ, số tiền, SKU, trạng thái đơn, tỉnh/thành (63 → 34)."),
             ("Khử trùng & cập nhật", "Trùng lặp giữ bản ghi từ file mới nhất; loại đơn test."),
             ("Hợp nhất", "Một bảng đơn hàng và một bảng quảng cáo cùng schema."),
             ("Ghi nhật ký", "Mỗi vấn đề có số dòng và cách xử lý để đối soát với file gốc.")]
    for i, (col, (head, desc)) in enumerate(zip(st.columns(len(steps)), steps), 1):
        with col.container(border=True, height="stretch"):
            st.markdown(f"**{i} · {head}**")
            st.caption(desc)

    st.markdown("##### Nhật ký làm sạch")
    st.dataframe(issues, hide_index=True, width="stretch", height=35 * (len(issues) + 1) + 3,
                 column_config={"Số dòng/ô": st.column_config.NumberColumn(format="localized", width="small"),
                                "Nguồn": st.column_config.TextColumn(width="small")})

    st.markdown("##### Ví dụ trước / sau")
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
            "sku": "SKU", "amount": st.column_config.NumberColumn("Thành tiền (₫)", format="localized"),
            "status": "Trạng thái", "province": "Tỉnh/thành"})

    st.markdown("##### Danh sách file đã đọc")
    st.dataframe(res.files, hide_index=True, width="stretch",
                 column_config={"Số dòng thô": st.column_config.NumberColumn(format="localized"),
                                "Dòng tiêu đề": st.column_config.NumberColumn(format="%d")})


# ============================================================================ TAB 4 — cập nhật
def render_update() -> None:
    c1, c2 = st.columns([1.25, 1], gap="large")
    with c1:
        st.markdown("##### Cách 1 · Tải file mới lên tại đây")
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
        st.markdown("##### Cách 2 · Thả file vào thư mục dữ liệu")
        st.markdown(
            "1. Xuất file từ Seller Center / trang quản trị như thường lệ.\n"
            "2. Chép vào thư mục `data/raw/` (giữ nguyên tên và định dạng gốc).\n"
            "3. Bấm **Làm mới dữ liệu** ở thanh bên.\n\n"
            "File chồng lấn ngày với file cũ không gây trùng: hệ thống giữ bản ghi từ file mới nhất.")

    if ss.uploads:
        base = load_dataset(SIG, ())
        st.success("Đã cập nhật — mọi tab đang hiển thị dữ liệu gộp.", icon=":material/check_circle:")

        def count(r, prefix):
            i = r.issues
            return int(i.loc[i["Vấn đề phát hiện"].str.startswith(prefix), "Số dòng/ô"].sum()) if len(i) else 0

        kpi_row([
            dict(label="File vừa nạp", value=fmt_num(len(ss.uploads))),
            dict(label="Đơn hàng mới", value=fmt_num(res.summary["n_orders"] - base.summary["n_orders"])),
            dict(label="Dòng sản phẩm mới", value=fmt_num(len(res.orders) - len(base.orders))),
            dict(label="Trạng thái cập nhật", value=fmt_num(count(res, "Đơn xuất hiện lại") - count(base, "Đơn xuất hiện lại")),
                 help="Đơn đã có trong dữ liệu cũ, nay có trạng thái mới (vd. Đang giao → Hoàn thành)."),
            dict(label="Dữ liệu đến ngày", value=f"{DATA_END:%d/%m}", delta_arrow="off",
                 delta=f"trước đó {base.summary['date_max']:%d/%m/%Y}", delta_color="off"),
        ])
        uploaded = res.files[res.files["File"].isin(ss.uploads)]
        st.dataframe(uploaded, hide_index=True, width="stretch",
                     column_config={"Số dòng thô": st.column_config.NumberColumn(format="localized")})

    st.markdown("##### Tải dữ liệu đã làm sạch")
    st.caption("Dùng để đối soát, đưa sang Excel/Power BI hoặc lưu trữ. File Excel gồm 4 sheet: "
               "đơn hàng, quảng cáo, nhật ký làm sạch, danh sách file nguồn.")
    d1, d2, _ = st.columns([1, 1, 1.2])
    d1.download_button("Excel (.xlsx)", data=partial(excel_export, SIG, UPS), icon=":material/download:",
                       file_name=f"du_lieu_sach_{DATA_END:%Y%m%d}.xlsx", width="stretch",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("Đơn hàng (.csv)", data=partial(csv_export, SIG, UPS), icon=":material/download:",
                       file_name=f"don_hang_sach_{DATA_END:%Y%m%d}.csv", mime="text/csv", width="stretch")


# ============================================================================ TAB 5 — hướng dẫn
GUIDE = """
#### Dashboard này làm gì
Gom file export **thô** từ nhiều kênh — mỗi kênh một kiểu cột, kiểu ngày, kiểu số tiền — thành một bộ dữ liệu
sạch, rồi trình bày thành các chỉ số dễ theo dõi. Không cần data platform riêng: chỉ cần thư mục chứa file.

#### Đọc từng tab
- **Tổng quan bán hàng** — doanh thu, đơn hàng, giá trị đơn, tỷ lệ hủy/hoàn; xu hướng theo kênh;
  cơ cấu kênh, danh mục, sản phẩm, tỉnh/thành. Rê chuột lên biểu đồ để xem số chi tiết; mở *Bảng số liệu* dưới
  mỗi biểu đồ để xem/copy số.
- **Hiệu quả quảng cáo** — chi phí, CTR, CPC, ROAS từng nền tảng và **MER** (doanh thu thật ÷ chi phí).
- **Chất lượng dữ liệu** — nhật ký từng lỗi đã phát hiện và cách xử lý, ví dụ dữ liệu trước/sau.
- **Cập nhật dữ liệu** — nạp file mới, xem dữ liệu đã thay đổi gì, tải bộ dữ liệu sạch.

#### Định nghĩa chỉ số
| Chỉ số | Cách tính |
|---|---|
| Doanh thu thuần | Tiền hàng sau giảm giá của đơn *Hoàn thành* + *Đang xử lý* |
| Đơn thành công | Số đơn không bị hủy / hoàn trả |
| Giá trị đơn trung bình (AOV) | Doanh thu thuần ÷ đơn thành công |
| Tỷ lệ hủy + hoàn | Đơn hủy hoặc hoàn trả ÷ tổng đơn đặt |
| ROAS (nền tảng báo cáo) | Giá trị chuyển đổi nền tảng tự ghi nhận ÷ chi phí |
| MER | Doanh thu thuần cả 4 kênh ÷ tổng chi phí quảng cáo |

So sánh *kỳ trước* = khoảng thời gian liền trước, cùng số ngày (hiện khi chọn 30/90 ngày hoặc tùy chọn).

#### Cập nhật dữ liệu hằng tuần / hằng tháng
1. Xuất file từ từng kênh như thường lệ — **không cần sửa file**.
2. Chép vào `data/raw/` rồi bấm **Làm mới dữ liệu** (hoặc tải lên ở tab Cập nhật dữ liệu).
3. Kiểm tra tab **Chất lượng dữ liệu** nếu có cảnh báo mới (ví dụ SKU lạ chưa có trong danh mục).

#### Khi có thay đổi
- **Sản phẩm mới** → thêm dòng vào `data/master/products.csv`.
- **Tỉnh/thành viết kiểu mới** → thêm vào `data/master/provinces.csv` (tên cũ → tên mới → vùng).
- **Kênh mới hoặc kênh đổi định dạng export** → khai báo cột trong `ORDER_SOURCES` (`src/pipeline.py`).

#### Dữ liệu thuộc về ai
Toàn bộ dữ liệu nằm trong thư mục của bạn. Chạy trên máy nội bộ bằng `streamlit run app.py` thì dữ liệu
không rời khỏi máy; tài khoản, file nguồn và mã nguồn đều do bạn quản lý.
"""


with tab_sales:
    render_sales()
with tab_ads:
    render_ads()
with tab_quality:
    render_quality()
with tab_update:
    render_update()
with tab_guide:
    st.markdown(GUIDE)

st.divider()
footer = [f"Thiết kế & phát triển: {settings.AUTHOR}"]
if settings.CONTACT:
    footer.append(settings.CONTACT)
if settings.REPO_URL:
    footer.append(f"[Mã nguồn]({settings.REPO_URL})")
footer.append("Dữ liệu mô phỏng, chỉ dùng để minh họa")
st.caption(" · ".join(footer))
