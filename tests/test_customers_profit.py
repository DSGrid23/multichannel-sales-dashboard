"""Kiểm thử phần khách hàng, lợi nhuận và lọc chéo giữa biểu đồ: chạy `pytest -q` ở thư mục gốc dự án."""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import charts as ch  # noqa: E402
from src import metrics as mx  # noqa: E402
from src import pipeline as pl  # noqa: E402


@pytest.fixture(scope="module")
def data():
    files = pl.list_input_files(pl.RAW_DIR)
    return pl.build_dataset([(p.name, p.read_bytes()) for p in files])


@pytest.fixture(scope="module")
def hist(data):
    return mx.add_customer_history(data.orders)


@pytest.fixture(scope="module")
def fees():
    return pl.fee_rates()


def _raw_buyer_values() -> set[str]:
    """Mọi giá trị ở cột người mua (username, email) của các file đơn hàng thô."""
    values = set()
    for path in pl.list_input_files(pl.RAW_DIR):
        for table in pl.read_tables(path.name, path.read_bytes()):
            kind = pl.classify(table["frame"].columns)
            if not kind or kind[0] != "orders":
                continue
            for col in pl.ORDER_SOURCES[kind[1]]["fields"].get("customer", []):
                if col in table["frame"].columns:
                    values |= {str(v).strip() for v in table["frame"][col].dropna() if str(v).strip()}
    return values


# ----------------------------------------------------------------------------- mã khách: chỉ lưu bản đã mã hóa
def test_raw_buyer_identifiers_never_reach_clean_data(data):
    raw = _raw_buyer_values()
    assert len(raw) > 1000                                    # file mẫu có cột người mua
    raw |= {re.sub(r"\s+", "", v).lower() for v in raw}
    o = data.orders
    for col in o.columns:
        if o[col].dtype == object or isinstance(o[col].dtype, pd.StringDtype):
            assert not (set(o[col].dropna().astype(str)) & raw), f"cột {col} chứa mã người mua gốc"
    ids = o["customer_id"].dropna().unique()
    assert all(re.fullmatch(r"(SP|TT|LZ|WEB)-[0-9a-f]{12}", i) for i in ids)


def test_customer_hash_normalises_and_is_per_channel():
    s = pd.Series(["Lan.Tran@Mail.com ", "lan.tran@mail.com", None, "  ", np.nan])
    ids, stats = pl.hash_customers(s, "Website")
    assert ids[0] == ids[1] and ids[0].startswith("WEB-")
    assert ids[2:].isna().all()
    assert stats == {"hashed": 2, "missing": 3, "normalized": 1}
    other, _ = pl.hash_customers(pd.Series(["lan.tran@mail.com"]), "Shopee")
    assert other[0].startswith("SP-") and other[0][3:] != ids[0][4:]


def test_customer_history_sequence(hist):
    ok = mx.success(hist)
    heads = ok[ok["customer_id"].notna()].drop_duplicates(["channel", "order_id"])
    heads = heads.sort_values(["customer_id", "order_datetime", "order_id"], kind="stable")
    g = heads.groupby("customer_id")
    assert (heads["cust_seq"].to_numpy() == (g.cumcount() + 1).to_numpy()).all()
    assert (heads["first_date"] == g["order_date"].transform("min")).all()
    first = heads["cust_seq"] == 1
    assert heads.loc[first, "prev_gap"].isna().all() and (heads.loc[~first, "prev_gap"] >= 0).all()
    assert hist.loc[~hist["status"].isin(mx.SUCCESS_STATUSES), "cust_seq"].isna().all()


def test_customer_kpis_are_consistent(hist):
    k = mx.customer_kpis(hist)
    assert k["customers"] > 0 and 0 < k["repeat_share"] < 1 and 0 < k["returning_rev_share"] < 1
    assert k["new_share"] == pytest.approx(1.0)               # toàn bộ lịch sử: ai cũng có đơn đầu trong kỳ
    assert k["orders_per_customer"] >= 1 + k["repeat_share"] - 1e-9


# ----------------------------------------------------------------------------- giữ chân khách
def test_cohort_retention(hist):
    end = hist["order_date"].max()
    rate, size = mx.cohort_retention(hist, hist, end)
    assert len(rate) >= 6 and (size > 0).all()
    assert rate[0].to_numpy() == pytest.approx([1.0] * len(rate))   # tháng mua đầu: 100% khách có đơn
    vals = rate.to_numpy(dtype=float)
    assert np.nanmin(vals) >= 0 and np.nanmax(vals) <= 1
    last = mx.last_full_month(end)
    for c, row in rate.iterrows():
        observable = (last.year - c.year) * 12 + (last.month - c.month)
        assert row[[k for k in rate.columns if k <= observable]].notna().all()
        assert row[[k for k in rate.columns if k > observable]].isna().all()


def test_repeat_within_and_gap(hist):
    end = hist["order_date"].max()
    r = mx.repeat_within(hist, hist, end, pl.CHANNEL_ORDER)
    assert (r["repeaters"] <= r["eligible"]).all() and r["rate"].between(0, 1).all()
    gd = mx.gap_distribution(hist)
    ok = mx.success(hist).drop_duplicates(["channel", "order_id"])
    assert gd["orders"].sum() == (ok["cust_seq"] > 1).sum()


def test_rfm_segments_cover_every_customer(hist):
    rf = mx.rfm(hist, hist, hist["order_date"].max())
    assert rf["segment"].notna().all()
    summ = mx.segment_summary(rf)
    assert list(summ.index) == mx.SEGMENT_NAMES
    assert summ["customers"].sum() == len(rf) == mx.customer_kpis(hist)["customers"]


# ----------------------------------------------------------------------------- lợi nhuận
def _ads_in(data, lines):
    return data.ads[data.ads["date"].between(lines["order_date"].min(), lines["order_date"].max())]


def test_profit_bridge_closes(data, fees):
    o = data.orders
    cp = mx.channel_pnl(o, o, _ads_in(data, o), fees)
    tot = mx.pnl_total(cp)
    assert tot["rev"] - tot["cogs"] - tot["fees"] == pytest.approx(tot["gross"], abs=1)
    assert tot["gross"] - tot["ads"] == pytest.approx(tot["contrib"], abs=1)
    assert tot["rev"] == pytest.approx(mx.order_kpis(o)["net_revenue"], abs=1)
    assert tot["ads"] == pytest.approx(_ads_in(data, o)["spend"].sum(), rel=1e-9)   # quảng cáo được phân bổ hết


def test_ads_allocation_by_target_channel():
    ads = pd.DataFrame({"target_channel": ["Shopee", pl.MULTI_CHANNEL], "spend": [100.0, 50.0]})
    alloc = mx.ads_by_channel(ads, pd.Series({"Shopee": 300.0, "Lazada": 100.0}))
    assert alloc["Shopee"] == pytest.approx(137.5) and alloc["Lazada"] == pytest.approx(12.5)
    assert alloc["TikTok Shop"] == 0 and alloc["Website"] == 0 and alloc.sum() == pytest.approx(150)


def test_filtered_pnl_prorates_ads(data, fees):
    o = data.orders
    ads = _ads_in(data, o)
    total = mx.channel_pnl(o, o, ads, fees)["ads"]
    parts = [mx.channel_pnl(o[o["category"] == c], o, ads, fees)["ads"] for c in o["category"].unique()]
    assert pd.concat(parts).groupby(level=0).sum().reindex(total.index).to_numpy() == pytest.approx(total.to_numpy())


def test_margin_tables_match_pnl(data, fees):
    o = data.orders
    gross = mx.pnl_total(mx.channel_pnl(o, o, _ads_in(data, o), fees))["gross"]
    for key in ("category", "product_name"):
        mt = mx.margin_table(o, fees, key)
        assert mt["gross"].sum() == pytest.approx(gross, abs=1)
        assert mt["margin"].between(-1, 1).all()


def test_campaigns_and_fees_master_files(data):
    camp = pl.load_campaigns()
    valid = set(pl.CHANNEL_ORDER) | {pl.MULTI_CHANNEL}
    assert set(camp.values()) <= valid
    assert set(data.ads["campaign"]) <= set(camp)               # chiến dịch nào cũng có kênh đích
    rates = pl.fee_rates()
    assert set(rates) == set(pl.CHANNEL_ORDER) and all(0 < r < 0.5 for r in rates.values())


# ----------------------------------------------------------------------------- sản phẩm mua cùng
def test_product_pairs_focus(data):
    focus = "Serum Vitamin C 30ml"
    pairs = mx.product_pairs(data.orders, top=5, focus=[focus])
    assert len(pairs) == 5 and (pairs["a"] == focus).all() and (pairs["b"] != focus).all()
    assert pairs["orders"].is_monotonic_decreasing
    ok = mx.success(data.orders)
    baskets = ok.groupby(["channel", "order_id"], observed=True)["product_name"].agg(set)
    b = pairs["b"].iloc[0]
    assert pairs["orders"].iloc[0] == sum(1 for items in baskets if {focus, b} <= items)


# ----------------------------------------------------------------------------- lọc chéo: mã hóa ↔ đọc lại
def test_selection_is_encoded_in_customdata_and_dims_others():
    fig = ch.hbar(["A", "B", "C"], [3, 2, 1], ["3", "2", "1"], ch.TOKENS["light"], sel=ch.Sel(["B"], 7))
    tr = fig.data[0]
    assert [list(c) for c in tr.customdata] == [["A", 7], ["B", 7], ["C", 7]]
    assert list(tr.marker.opacity) == pytest.approx([ch.DIM_OPACITY, 1, ch.DIM_OPACITY])
    # Plotly cần `selected`/`unselected` khi độ mờ là mảng, nếu không bấm lần hai sẽ lỗi và không gửi sự kiện
    assert tr.selected.marker.opacity == 1 and tr.unselected.marker.opacity == ch.DIM_OPACITY
    assert fig.layout.clickmode == "event+select" and fig.layout.dragmode is False


def test_heatmap_cells_are_clickable_pairs():
    z = pd.DataFrame([[1, 2], [3, 4]], index=["Da", "Tóc"], columns=["Shopee", "Lazada"])
    fig = ch.heatmap(z, ch.TOKENS["light"], sel=ch.Sel([], 2), sel_rows=["Da"], sel_cols=["Lazada"])
    overlay = fig.data[-1]
    assert overlay.type == "scatter" and len(overlay.customdata) == 4
    assert list(overlay.customdata[1][0]) == ["Da", "Lazada"] and overlay.customdata[1][1] == 2


@pytest.mark.parametrize("event, expected", [
    ({"selection": {"points": [{"customdata": ["Shopee", 3]}]}}, ["Shopee"]),
    ({"selection": {"points": [{"customdata": [["Da", "Lazada"], 0]}]}}, [("Da", "Lazada")]),
    ({"selection": {"points": [{"customdata": [{"0": "Da", "1": "Lazada"}, 0]}]}}, [("Da", "Lazada")]),
    ({"selection": {"points": []}}, []),
    ({"selection": {"points": [{"x": 1}]}}, None),            # điểm không gắn phần tử (vd. nhãn quần đảo)
    (None, []),
])
def test_picked_members(event, expected):
    assert ch.picked_members(event) == expected


def test_toggle_pick():
    assert ch.toggle_pick(["B"], ["A"]) == ["B"]
    assert ch.toggle_pick(["B"], ["B"]) == []                 # bấm lại đúng phần tử đang lọc → bỏ lọc
    assert ch.toggle_pick([], ["A"]) == []
