"""Kiểm thử pipeline: chạy `pytest -q` ở thư mục gốc dự án."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import metrics as mx  # noqa: E402
from src import pipeline as pl  # noqa: E402


def _build(*folders):
    files = [p for f in folders for p in pl.list_input_files(f)]
    return pl.build_dataset([(p.name, p.read_bytes()) for p in files])


@pytest.fixture(scope="module")
def base():
    return _build(pl.RAW_DIR)


@pytest.fixture(scope="module")
def updated():
    return _build(pl.RAW_DIR, pl.UPDATE_DIR)


# ----------------------------------------------------------------------------- toàn bộ dữ liệu
def test_every_file_recognised(base):
    assert not base.files["Nhận diện"].str.startswith(("Không", "Lỗi")).any()
    assert set(base.orders["channel"].astype(str)) == set(pl.CHANNEL_ORDER)
    assert set(base.ads["platform"].astype(str)) == set(pl.PLATFORM_ORDER)


def test_no_duplicate_lines(base):
    assert not base.orders.duplicated(["channel", "order_id", "sku"]).any()


def test_provinces_are_the_34_new_units(base):
    provinces = pd.read_csv(pl.MASTER_DIR / "provinces.csv")
    assert provinces["ten_tinh_moi"].nunique() == 34
    assert set(base.orders["province"]) <= set(provinces["ten_tinh_moi"]) | {pl.UNKNOWN}


def test_skus_exist_in_catalog(base):
    products = pd.read_csv(pl.MASTER_DIR / "products.csv")
    assert set(base.orders["sku"]) <= set(products["sku"])


def test_website_total_reconciles_with_raw_file(base):
    raw = pd.read_csv(pl.RAW_DIR / "Website_Orders_2026.csv", dtype={"tags": str})
    expected = raw.loc[~raw["tags"].fillna("").str.contains("test"), "line_total"].sum()
    assert base.orders.loc[base.orders["channel"] == "Website", "amount"].sum() == expected


def test_lazada_unit_rows_collapse_without_loss(base):
    raw = pd.read_csv(pl.RAW_DIR / "Lazada_Orders_2026-01-01_2026-11-30.csv", dtype=str)
    assert base.orders.loc[base.orders["channel"] == "Lazada", "quantity"].sum() == len(raw)


def test_google_ads_total_row_not_double_counted(base):
    raw = pd.read_excel(pl.RAW_DIR / "Ads_Spend_2026-01-01_2026-11-30.xlsx", sheet_name="Google Ads", header=2)
    detail = raw[~raw["Day"].astype(str).str.startswith("Total")]
    expected = detail["Cost"].astype(str).str.replace(",", "").astype(float).sum()
    assert base.ads.loc[base.ads["platform"] == "Google Ads", "spend"].sum() == pytest.approx(expected)


# ----------------------------------------------------------------------------- cập nhật dữ liệu
def test_update_appends_and_refreshes_status(base, updated):
    assert updated.summary["date_max"] > base.summary["date_max"]
    assert updated.summary["n_orders"] > base.summary["n_orders"]
    key = ["channel", "order_id", "sku"]
    assert not updated.orders.duplicated(key).any()
    merged = base.orders.merge(updated.orders, on=key, suffixes=("_old", "_new"))
    changed = merged[merged["status_old"] != merged["status_new"]]
    assert len(changed) > 0
    assert set(changed["status_old"]) == {"Đang xử lý"}       # chỉ đơn đang giao mới đổi trạng thái


# ----------------------------------------------------------------------------- quy tắc chuẩn hóa
def _ctx():
    products, provinces = pl.load_master()
    return pl.Context(pl.SkuResolver(products), pl.ProvinceResolver(provinces))


def test_us_style_dates_are_not_swapped():
    frame = pd.DataFrame({"Order ID": ["1"], "Order Status": ["Completed"], "Seller SKU": ["SK01"],
                          "Product Name": ["x"], "Quantity": ["1"], "SKU Subtotal After Discount": ["189,000"],
                          "Created Time": ["03/04/2026 02:15:00 PM"], "Province": ["Hanoi"]})
    out = pl.clean_orders(frame, "TikTok Shop", "t.csv", _ctx())
    assert out.loc[0, "order_datetime"] == pd.Timestamp("2026-03-04 14:15:00")   # 4/3, không phải 3/4
    assert out.loc[0, "amount"] == 189_000
    assert out.loc[0, "province"] == "Hà Nội"


@pytest.mark.parametrize("raw, expected", [
    ("TP.HCM", "TP. Hồ Chí Minh"), ("Ho Chi Minh City", "TP. Hồ Chí Minh"), ("Bình Dương", "TP. Hồ Chí Minh"),
    ("Bà Rịa - Vũng Tàu", "TP. Hồ Chí Minh"), ("Thừa Thiên Huế", "Huế"), ("Quảng Nam", "Đà Nẵng"),
    ("Ha Noi", "Hà Nội"), ("Đăk Lăk", "Đắk Lắk"), ("Kon Tum", "Quảng Ngãi"), ("Hải Dương", "Hải Phòng"),
])
def test_province_variants(raw, expected):
    _, provinces = pl.load_master()
    resolved, _ = pl.ProvinceResolver(provinces).resolve(pd.Series([raw]))
    assert resolved.iloc[0] == expected


@pytest.mark.parametrize("raw, expected", [
    ("459.000", 459_000), ("₫918,000", 918_000), ("459000.00", 459_000), ("1,234,567", 1_234_567),
    ("VND 2.500.000", 2_500_000), (1_250_000, 1_250_000),
])
def test_money_parsing(raw, expected):
    value, _ = pl.parse_money(pd.Series([raw], dtype=object))
    assert value.iloc[0] == expected


def test_sku_normalisation_and_recovery():
    products, _ = pl.load_master()
    sku, stats = pl.SkuResolver(products).resolve(
        pd.Series([" sk03 ", "HC01-V2", None], dtype=object),
        pd.Series(["", "", "Serum Vitamin C 30ml"], dtype=object))
    assert sku.tolist() == ["SK03", "HC01", "SK03"]
    assert stats["recovered"] == 1


# ----------------------------------------------------------------------------- chỉ số & định dạng
def test_vietnamese_number_format():
    assert mx.fmt_num(1_234_567.89, 1) == "1.234.567,9"
    assert mx.fmt_vnd(10_440_000_000) == "10,44 tỷ ₫"
    assert mx.fmt_pct(0.0994) == "9,9%"


def test_only_complete_weeks_are_plotted():
    weeks = mx.complete_weeks(mx.Period(pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-31")))
    assert weeks == [pd.Timestamp("2026-01-05"), pd.Timestamp("2026-01-12"), pd.Timestamp("2026-01-19")]


# ----------------------------------------------------------------------------- bản đồ & bộ lọc
def test_map_has_exactly_the_34_provinces():
    import json
    geo = json.loads((pl.MASTER_DIR / "vn_provinces_34.geojson").read_text(encoding="utf-8"))
    names = {f["properties"]["name"] for f in geo["features"]}
    provinces = pd.read_csv(pl.MASTER_DIR / "provinces.csv")
    assert names == set(provinces["ten_tinh_moi"]) and len(geo["features"]) == 34


def test_combined_filters(base):
    p = mx.Period(base.summary["date_min"], base.summary["date_max"])
    sub = mx.filter_lines(base.orders, p, channels=["TikTok Shop"], regions=["Miền Nam"], categories=["Trang điểm"])
    assert len(sub) > 0
    assert set(sub["channel"].astype(str)) == {"TikTok Shop"}
    assert set(sub["region"]) == {"Miền Nam"} and set(sub["category"]) == {"Trang điểm"}
    assert len(mx.filter_lines(base.orders, p, channels=[])) == len(mx.filter_lines(base.orders, p))


# ----------------------------------------------------------------------------- phân tích bổ sung
def _full_period(orders):
    return mx.Period(orders["order_date"].min(), orders["order_date"].max())


def test_revenue_bridge_closes(base):
    b = mx.revenue_bridge(base.orders)
    assert b["gross"] - b["discount"] - b["cancelled"] - b["returned"] - b["other"] == pytest.approx(b["net"], abs=1)
    assert b["net"] == pytest.approx(mx.order_kpis(base.orders)["net_revenue"], abs=1)
    assert min(b["discount"], b["cancelled"], b["returned"]) >= 0


def test_daily_revenue_matches_total(base):
    o = base.orders
    daily = mx.daily_revenue(o, _full_period(o))
    assert len(daily) == _full_period(o).days
    assert daily["rev"].sum() == pytest.approx(mx.success(o)["amount"].sum(), abs=1)


def test_shares_sum_to_100(base):
    o = base.orders
    basket = mx.basket_size_share(o, pl.CHANNEL_ORDER)
    assert basket.sum(axis=1).to_numpy() == pytest.approx([1.0] * len(basket))
    prof = mx.hour_profile(o, pl.CHANNEL_ORDER)
    assert prof.sum(axis=0).to_numpy() == pytest.approx([100.0] * prof.shape[1])


def test_abc_classes_follow_cumulative_share(base):
    c = mx.concentration(base.orders)
    assert c["cum"].iloc[-1] == pytest.approx(1.0)
    assert c["rev"].is_monotonic_decreasing
    first_b = c.index[c["abc"] != "A"][0]
    assert c.loc[first_b - 1, "cum"] >= 0.8 - 1e-9          # nhóm A vừa đủ chạm 80%
    assert list(c["abc"]) == sorted(c["abc"])               # A trước B trước C


def test_growth_grain_falls_back_to_weeks(base):
    o = base.orders
    full, g1 = mx.period_growth(o, _full_period(o))
    assert g1 == "Tháng" and len(full) >= 2
    end = o["order_date"].max()
    short, g2 = mx.period_growth(o, mx.Period(end - pd.Timedelta(days=29), end))
    assert g2 == "Tuần"
    week, g3 = mx.period_growth(o, mx.Period(end - pd.Timedelta(days=6), end))
    assert g3 is None and week.empty


def test_order_value_quantiles_are_ordered(base):
    s = mx.order_value_stats(base.orders, pl.CHANNEL_ORDER)
    assert set(s.index) == set(pl.CHANNEL_ORDER)
    for _, r in s.iterrows():
        assert r["p05"] <= r["q1"] <= r["median"] <= r["q3"] <= r["p95"]
