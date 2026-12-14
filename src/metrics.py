"""Chỉ số, tổng hợp theo thời gian và định dạng số kiểu Việt Nam."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.pipeline import CHANNEL_ORDER, MULTI_CHANNEL, SUCCESS_STATUSES

BAD_STATUSES = ("Đã hủy", "Hoàn trả")


# ----------------------------------------------------------------------------- định dạng
def fmt_num(x, digits: int = 0) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    s = f"{x:,.{digits}f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def fmt_vnd(x, compact: bool = True) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    a = abs(x)
    if compact and a >= 1e9:
        return f"{fmt_num(x / 1e9, 2)} tỷ ₫"
    if compact and a >= 1e6:
        return f"{fmt_num(x / 1e6, 1)} tr ₫"
    if compact and a >= 1e4:
        return f"{fmt_num(x / 1e3, 0)}k ₫"
    return f"{fmt_num(x)} ₫"


def fmt_pct(x, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{fmt_num(x * 100, digits)}%"


def fmt_x(x, digits: int = 1) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "–"
    return f"{fmt_num(x, digits)}x"


def delta_pct(cur, prev) -> str | None:
    if prev is None or cur is None or not np.isfinite(prev) or prev == 0 or not np.isfinite(cur):
        return None
    ch = cur / prev - 1
    return f"{'+' if ch >= 0 else '-'}{fmt_num(abs(ch) * 100, 1)}%"


def delta_points(cur, prev) -> str | None:
    if prev is None or cur is None or not np.isfinite(prev) or not np.isfinite(cur):
        return None
    ch = (cur - prev) * 100
    return f"{'+' if ch >= 0 else '-'}{fmt_num(abs(ch), 1)} điểm %"


def delta_ratio(cur, prev) -> str | None:
    if prev is None or cur is None or not np.isfinite(prev) or not np.isfinite(cur):
        return None
    ch = cur - prev
    return f"{'+' if ch >= 0 else '-'}{fmt_num(abs(ch), 2)}x"


# ----------------------------------------------------------------------------- khoảng thời gian
@dataclass(frozen=True)
class Period:
    start: pd.Timestamp
    end: pd.Timestamp

    @property
    def days(self) -> int:
        return int((self.end - self.start).days) + 1

    def previous(self) -> "Period":
        return Period(self.start - pd.Timedelta(days=self.days), self.start - pd.Timedelta(days=1))

    def label(self) -> str:
        return f"{self.start:%d/%m/%Y} – {self.end:%d/%m/%Y}"


def week_start(dates: pd.Series) -> pd.Series:
    return dates - pd.to_timedelta(dates.dt.weekday, unit="D")


def complete_weeks(p: Period) -> list[pd.Timestamp]:
    first = p.start + pd.Timedelta(days=(7 - p.start.weekday()) % 7)
    weeks = pd.date_range(first, p.end, freq="7D")
    return [w for w in weeks if w + pd.Timedelta(days=6) <= p.end]


def complete_months(p: Period) -> list[pd.Timestamp]:
    months = pd.date_range(p.start.replace(day=1), p.end, freq="MS")
    return [m for m in months if m >= p.start and (m + pd.offsets.MonthEnd(0)) <= p.end]


# ----------------------------------------------------------------------------- lọc & KPI
def filter_lines(orders: pd.DataFrame, p: Period, channels=None, categories=None, products=None,
                 regions=None, provinces=None) -> pd.DataFrame:
    """Danh sách rỗng hoặc None = không lọc theo tiêu chí đó."""
    mask = orders["order_date"].between(p.start, p.end)
    for col, values in (("channel", channels), ("category", categories), ("product_name", products),
                        ("region", regions), ("province", provinces)):
        if values:
            mask &= orders[col].isin(values)
    return orders[mask]


def filter_ads(ads: pd.DataFrame, p: Period, platforms=None, campaigns=None) -> pd.DataFrame:
    mask = ads["date"].between(p.start, p.end)
    if platforms:
        mask &= ads["platform"].isin(platforms)
    if campaigns:
        mask &= ads["campaign"].isin(campaigns)
    return ads[mask]


def success(lines: pd.DataFrame) -> pd.DataFrame:
    return lines[lines["status"].isin(SUCCESS_STATUSES)]


def order_level(lines: pd.DataFrame) -> pd.DataFrame:
    return lines.drop_duplicates(["channel", "order_id"])


def order_kpis(lines: pd.DataFrame) -> dict:
    ok = success(lines)
    net = float(ok["amount"].sum())
    n_ok = len(order_level(ok))
    orders = order_level(lines)
    n_all = len(orders)
    n_bad = int(orders["status"].isin(BAD_STATUSES).sum())
    return {
        "net_revenue": net,
        "gmv": float(lines["amount"].sum()),
        "orders_ok": n_ok,
        "orders_all": n_all,
        "aov": net / n_ok if n_ok else np.nan,
        "units": int(ok["quantity"].sum()),
        "bad_rate": n_bad / n_all if n_all else np.nan,
    }


def ads_kpis(ads: pd.DataFrame, net_revenue_all: float) -> dict:
    spend = float(ads["spend"].sum())
    impr = float(ads["impressions"].sum())
    clicks = float(ads["clicks"].sum())
    conv = float(ads["conv_value"].sum())
    return {
        "spend": spend,
        "clicks": clicks,
        "ctr": clicks / impr if impr else np.nan,
        "cpc": spend / clicks if clicks else np.nan,
        "roas_platform": conv / spend if spend else np.nan,
        "mer": net_revenue_all / spend if spend else np.nan,
    }


def weekly_kpis(lines: pd.DataFrame, p: Period, n: int = 12) -> pd.DataFrame:
    weeks = complete_weeks(p)[-n:]
    cols = ["net_revenue", "orders_ok", "aov", "units", "bad_rate"]
    if len(weeks) < 2:
        return pd.DataFrame(columns=cols)
    df = lines.assign(week=week_start(lines["order_date"]))
    df = df[df["week"].isin(weeks)]
    ok = success(df)
    rev = ok.groupby("week")["amount"].sum().reindex(weeks, fill_value=0)
    n_ok = order_level(ok).groupby("week").size().reindex(weeks, fill_value=0)
    units = ok.groupby("week")["quantity"].sum().reindex(weeks, fill_value=0)
    allo = order_level(df)
    n_all = allo.groupby("week").size().reindex(weeks, fill_value=0)
    n_bad = allo[allo["status"].isin(BAD_STATUSES)].groupby("week").size().reindex(weeks, fill_value=0)
    out = pd.DataFrame({"net_revenue": rev, "orders_ok": n_ok, "units": units})
    out["aov"] = rev / n_ok.replace(0, np.nan)
    out["bad_rate"] = n_bad / n_all.replace(0, np.nan)
    return out[cols]


def weekly_ads(ads: pd.DataFrame, lines_all: pd.DataFrame, p: Period, n: int = 12) -> pd.DataFrame:
    weeks = complete_weeks(p)[-n:]
    if len(weeks) < 2:
        return pd.DataFrame(columns=["spend", "clicks", "ctr", "cpc", "roas_platform", "mer"])
    a = ads.assign(week=week_start(ads["date"]))
    a = a[a["week"].isin(weeks)].groupby("week")[["spend", "impressions", "clicks", "conv_value"]].sum().reindex(weeks, fill_value=0)
    ok = success(lines_all)
    rev = ok.assign(week=week_start(ok["order_date"])).groupby("week")["amount"].sum().reindex(weeks, fill_value=0)
    spend = a["spend"].replace(0, np.nan)
    return pd.DataFrame({
        "spend": a["spend"], "clicks": a["clicks"],
        "ctr": a["clicks"] / a["impressions"].replace(0, np.nan),
        "cpc": a["spend"] / a["clicks"].replace(0, np.nan),
        "roas_platform": a["conv_value"] / spend, "mer": rev / spend,
    })


# ----------------------------------------------------------------------------- chuỗi thời gian
GRAINS = ["Ngày", "Tuần", "Tháng"]


def period_key(dates: pd.Series, grain: str) -> pd.Series:
    if grain == "Tuần":
        return week_start(dates)
    if grain == "Tháng":
        return dates.dt.to_period("M").dt.to_timestamp()
    return dates


def periods_for(p: Period, grain: str) -> list[pd.Timestamp]:
    if grain == "Tuần":
        return complete_weeks(p)
    if grain == "Tháng":
        return complete_months(p)
    return list(pd.date_range(p.start, p.end, freq="D"))


def series_by(df: pd.DataFrame, date_col: str, value_col: str, group_col: str, groups: list[str],
              p: Period, grain: str, last_date: dict | None = None) -> pd.DataFrame:
    """Bảng rộng: index = đầu kỳ (chỉ kỳ đủ ngày), cột = nhóm. Kỳ sau ngày dữ liệu cuối của nhóm -> NaN."""
    periods = periods_for(p, grain)
    if not periods:
        return pd.DataFrame(columns=groups)
    key = period_key(df[date_col], grain)
    wide = (df.assign(__period=key).groupby(["__period", group_col], observed=False)[value_col].sum()
            .unstack(group_col).reindex(index=periods, columns=groups).fillna(0.0))
    if last_date:
        for g in groups:
            if g in last_date and pd.notna(last_date[g]):
                wide.loc[wide.index > last_date[g], g] = np.nan
    return wide


# ----------------------------------------------------------------------------- nhận định tự động
def insights(lines: pd.DataFrame, p: Period) -> list[str]:
    ok = success(lines)
    if ok.empty:
        return []
    out = []
    by_ch = ok.groupby("channel", observed=True)["amount"].sum().sort_values(ascending=False)
    if len(by_ch) > 1:
        out.append(f"**{by_ch.index[0]}** dẫn đầu, chiếm {fmt_pct(by_ch.iloc[0] / by_ch.sum(), 0)} doanh thu thuần.")
    months = complete_months(p)
    if len(months) >= 3 and len(by_ch) > 1:
        first, last = months[0], months[-1]
        m = ok.assign(_m=period_key(ok["order_date"], "Tháng")).groupby(["channel", "_m"], observed=True)["amount"].sum()
        growth = {}
        for ch in by_ch.index:
            a, b = m.get((ch, first), 0), m.get((ch, last), 0)
            if a > 0:
                growth[ch] = b / a
        if growth:
            best = max(growth, key=growth.get)
            if growth[best] >= 1.1:
                out.append(f"**{best}** tăng nhanh nhất: doanh thu tháng {last:%m/%Y} gấp "
                           f"{fmt_num(growth[best], 1)} lần tháng {first:%m/%Y}.")
    daily = ok.groupby("order_date")["amount"].sum()
    if len(daily) >= 14:
        peak = daily.idxmax()
        out.append(f"Ngày bán cao nhất **{peak:%d/%m}** đạt {fmt_vnd(daily.max())}, "
                   f"gấp {fmt_num(daily.max() / daily.mean(), 1)} lần trung bình ngày.")
    allo = order_level(lines)
    rate = allo.assign(_bad=allo["status"].isin(BAD_STATUSES)).groupby("channel", observed=True)["_bad"].mean()
    if len(rate) > 1:
        worst = rate.idxmax()
        out.append(f"Tỷ lệ hủy + hoàn cao nhất ở **{worst}** ({fmt_pct(rate.max())}), "
                   f"so với {fmt_pct(rate.drop(worst).mean())} trung bình các kênh còn lại.")
    cat = ok.groupby("category")["amount"].sum()
    if len(cat) > 1:
        out.append(f"Danh mục **{cat.idxmax()}** đóng góp {fmt_pct(cat.max() / cat.sum(), 0)} doanh thu thuần.")
    return out


def channel_last_dates(orders: pd.DataFrame) -> dict:
    return orders.groupby("channel", observed=True)["order_date"].max().to_dict()




# ----------------------------------------------------------------------------- bảng phân tích theo trang
def _rate(num: pd.Series, den: pd.Series) -> pd.Series:
    return num.reindex(den.index, fill_value=0) / den.replace(0, np.nan)


def channel_scorecard(lines: pd.DataFrame, prev_lines: pd.DataFrame | None = None) -> pd.DataFrame:
    ok = success(lines)
    allo = order_level(lines)
    by = ok.groupby("channel", observed=True)
    rev = by["amount"].sum()
    units = by["quantity"].sum()
    n_ok = order_level(ok).groupby("channel", observed=True).size()
    n_all = allo.groupby("channel", observed=True).size()
    n_cancel = allo[allo["status"] == "Đã hủy"].groupby("channel", observed=True).size()
    n_ret = allo[allo["status"] == "Hoàn trả"].groupby("channel", observed=True).size()
    df = pd.DataFrame({"rev": rev, "orders_ok": n_ok, "units": units}).reindex(n_all.index).fillna(0)
    df["share"] = df["rev"] / df["rev"].sum() if df["rev"].sum() else np.nan
    df["aov"] = (df["rev"] / df["orders_ok"].replace(0, np.nan)).round(0)
    df["units_per_order"] = df["units"] / df["orders_ok"].replace(0, np.nan)
    df["cancel_rate"] = _rate(n_cancel, n_all)
    df["return_rate"] = _rate(n_ret, n_all)
    df["growth"] = np.nan
    if prev_lines is not None and len(prev_lines):
        prev_rev = success(prev_lines).groupby("channel", observed=True)["amount"].sum()
        df["growth"] = df["rev"] / prev_rev.reindex(df.index).replace(0, np.nan) - 1
    order = [c for c in CHANNEL_ORDER if c in df.index]
    return df.reindex(order)


def share_over_time(lines: pd.DataFrame, p: Period, group_col: str, groups: list[str], grain: str) -> pd.DataFrame:
    wide = series_by(success(lines), "order_date", "amount", group_col, groups, p, grain)
    total = wide.sum(axis=1).replace(0, np.nan)
    return wide.div(total, axis=0)


def product_table(lines: pd.DataFrame) -> pd.DataFrame:
    ok = success(lines)
    total = float(ok["amount"].sum()) or np.nan
    g = (ok.assign(list_value=ok["quantity"] * ok["list_price"])
         .groupby(["product_name", "category"], observed=True)
         .agg(rev=("amount", "sum"), units=("quantity", "sum"), list_value=("list_value", "sum")))
    units_all = lines.groupby("product_name")["quantity"].sum()
    units_ret = lines[lines["status"] == "Hoàn trả"].groupby("product_name")["quantity"].sum()
    g = g.reset_index()
    g["share"] = g["rev"] / total
    g["avg_price"] = (g["rev"] / g["units"].replace(0, np.nan)).round(0)
    g["discount"] = 1 - g["rev"] / g["list_value"].replace(0, np.nan)
    g["return_rate"] = g["product_name"].map(_rate(units_ret, units_all))
    return g.sort_values("rev", ascending=False).reset_index(drop=True)


def category_channel_share(lines: pd.DataFrame, categories: list[str]) -> pd.DataFrame:
    """Cơ cấu danh mục trong từng kênh: mỗi cột (kênh) cộng lại 100%."""
    ok = success(lines)
    pv = ok.pivot_table(index="category", columns="channel", values="amount", aggfunc="sum", observed=True).fillna(0)
    pv = pv.reindex(index=[c for c in categories if c in pv.index],
                    columns=[c for c in CHANNEL_ORDER if c in pv.columns])
    return pv / pv.sum(axis=0).replace(0, np.nan)


def province_table(lines: pd.DataFrame) -> pd.DataFrame:
    ok = success(lines)
    total = float(ok["amount"].sum()) or np.nan
    allo = order_level(lines)
    g = ok.groupby(["province", "region"]).agg(rev=("amount", "sum")).reset_index()
    n_ok = order_level(ok).groupby("province").size()
    n_all = allo.groupby("province").size()
    n_bad = allo[allo["status"].isin(BAD_STATUSES)].groupby("province").size()
    g["orders_ok"] = g["province"].map(n_ok).fillna(0).astype(int)
    g["aov"] = (g["rev"] / g["orders_ok"].replace(0, np.nan)).round(0)
    g["share"] = g["rev"] / total
    g["bad_rate"] = g["province"].map(_rate(n_bad, n_all))
    return g.sort_values("rev", ascending=False).reset_index(drop=True)


def region_channel_share(lines: pd.DataFrame, regions: list[str]) -> pd.DataFrame:
    """Cơ cấu kênh trong từng vùng: mỗi hàng (vùng) cộng lại 100%."""
    ok = success(lines)
    pv = ok.pivot_table(index="region", columns="channel", values="amount", aggfunc="sum", observed=True).fillna(0)
    pv = pv.reindex(index=[r for r in regions if r in pv.index], columns=[c for c in CHANNEL_ORDER if c in pv.columns])
    return pv.div(pv.sum(axis=1).replace(0, np.nan), axis=0)


WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def weekday_hour(lines: pd.DataFrame) -> pd.DataFrame:
    """Số đơn đặt theo thứ trong tuần × giờ trong ngày."""
    o = order_level(lines)
    z = pd.crosstab(o["order_datetime"].dt.weekday, o["order_datetime"].dt.hour)
    z = z.reindex(index=range(7), columns=range(24), fill_value=0)
    z.index = WEEKDAYS
    z.columns = [f"{h}h" for h in range(24)]
    return z


def product_pairs(lines: pd.DataFrame, top: int = 8, focus: list | None = None) -> pd.DataFrame:
    """Cặp sản phẩm hay xuất hiện cùng một đơn (đơn thành công) — gợi ý combo / bán kèm.
    `focus`: chỉ lấy cặp có sản phẩm này, đặt nó ở cột A (vd. sản phẩm đang được lọc)."""
    from collections import Counter
    from itertools import combinations

    ok = success(lines)
    baskets = ok.groupby(["channel", "order_id"], observed=True)["product_name"].agg(lambda x: sorted(set(x)))
    pair_n, item_n = Counter(), Counter()
    for items in baskets:
        item_n.update(items)
        pair_n.update(combinations(items, 2))
    pairs = pair_n.most_common()
    if focus:
        f = set(focus)
        pairs = [((a, b) if a in f else (b, a), n) for (a, b), n in pairs if a in f or b in f]
    rows = [{"a": a, "b": b, "orders": n, "share_of_a": n / item_n[a], "share_of_b": n / item_n[b]}
            for (a, b), n in pairs[:top]]
    return pd.DataFrame(rows, columns=["a", "b", "orders", "share_of_a", "share_of_b"])


# ----------------------------------------------------------------------------- phân tích bổ sung
def daily_revenue(lines: pd.DataFrame, p: Period) -> pd.DataFrame:
    """Doanh thu thuần và số đơn thành công của từng ngày trong kỳ (ngày không có đơn = 0)."""
    ok = success(lines)
    days = pd.date_range(p.start.normalize(), p.end.normalize(), freq="D")
    rev = ok.groupby("order_date")["amount"].sum()
    n = ok[["channel", "order_id", "order_date"]].drop_duplicates().groupby("order_date").size()
    return pd.DataFrame({"rev": rev.reindex(days).fillna(0.0).to_numpy(),
                         "orders": n.reindex(days).fillna(0).astype(int).to_numpy()}, index=days)


def revenue_bridge(lines: pd.DataFrame) -> dict:
    """Từ giá trị niêm yết của mọi đơn đặt đến doanh thu thuần: trừ giảm giá, đơn hủy, hoàn trả."""
    gross = float((lines["quantity"] * lines["list_price"]).sum())
    paid = float(lines["amount"].sum())
    by_status = lines.groupby("status")["amount"].sum()
    cancelled = float(by_status.get("Đã hủy", 0.0))
    returned = float(by_status.get("Hoàn trả", 0.0))
    net = float(success(lines)["amount"].sum())
    return dict(gross=gross, discount=gross - paid, cancelled=cancelled, returned=returned,
                other=paid - cancelled - returned - net, net=net)


def period_growth(lines: pd.DataFrame, p: Period) -> tuple[pd.DataFrame, str | None]:
    """Doanh thu thuần từng kỳ trọn vẹn và mức thay đổi so với kỳ liền trước.
    Theo tháng nếu có >= 3 tháng trọn vẹn, không thì theo tuần (>= 3 tuần); không đủ thì trả về bảng rỗng."""
    for grain in ("Tháng", "Tuần"):
        periods = periods_for(p, grain)
        if len(periods) >= 3:
            ok = success(lines)
            rev = ok.groupby(period_key(ok["order_date"], grain))["amount"].sum().reindex(periods).fillna(0.0)
            out = pd.DataFrame({"rev": rev, "prev": rev.shift(1)})
            out["growth"] = out["rev"] / out["prev"].replace(0, np.nan) - 1
            return out.iloc[1:], grain
    return pd.DataFrame(columns=["rev", "prev", "growth"]), None


def order_value_stats(lines: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Phân bố giá trị đơn thành công theo kênh: phân vị 5–25–50–75–95, trung bình, số đơn."""
    ok = success(lines)
    v = ok.groupby(["channel", "order_id"], observed=True)["amount"].sum().reset_index()
    rows = []
    for g in groups:
        s = v.loc[v["channel"] == g, "amount"]
        if len(s) < 5:
            continue
        q = s.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
        rows.append(dict(channel=g, orders=len(s), p05=q[0.05], q1=q[0.25], median=q[0.5], q3=q[0.75],
                         p95=q[0.95], mean=float(s.mean())))
    cols = ["orders", "p05", "q1", "median", "q3", "p95", "mean"]
    return pd.DataFrame(rows).set_index("channel")[cols] if rows else pd.DataFrame(columns=cols)


def overall_median_order(lines: pd.DataFrame) -> float:
    ok = success(lines)
    v = ok.groupby(["channel", "order_id"], observed=True)["amount"].sum()
    return float(v.median()) if len(v) else float("nan")


def basket_size_share(lines: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Tỷ trọng đơn thành công theo số sản phẩm trong đơn (1 / 2 / 3+), từng kênh."""
    ok = success(lines)
    q = ok.groupby(["channel", "order_id"], observed=True)["quantity"].sum().reset_index()
    q["bucket"] = pd.cut(q["quantity"], [0, 1, 2, np.inf], labels=BASKET_LABELS)
    t = q.groupby(["channel", "bucket"], observed=False).size().unstack("bucket").reindex(groups).dropna(how="all")
    return t.div(t.sum(axis=1), axis=0)


BASKET_LABELS = ["1 sản phẩm", "2 sản phẩm", "3+ sản phẩm"]


def concentration(lines: pd.DataFrame, key: str = "product_name") -> pd.DataFrame:
    """Đường tập trung doanh thu (Pareto) và phân nhóm ABC: A = 80% doanh thu đầu, B = 15% tiếp, C = phần còn lại."""
    ok = success(lines)
    s = ok.groupby(key)["amount"].sum().sort_values(ascending=False)
    s = s[s > 0]
    if s.empty:
        return pd.DataFrame(columns=["name", "rev", "share", "cum", "rank", "pct_items", "abc"])
    df = pd.DataFrame({"name": s.index, "rev": s.to_numpy()})
    df["share"] = df["rev"] / df["rev"].sum()
    df["cum"] = df["share"].cumsum()
    df["rank"] = np.arange(1, len(df) + 1)
    df["pct_items"] = df["rank"] / len(df)
    before = df["cum"] - df["share"]
    df["abc"] = np.where(before < 0.8 - 1e-9, "A", np.where(before < 0.95 - 1e-9, "B", "C"))
    return df


def hour_profile(lines: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """% số đơn đặt theo giờ trong ngày của từng kênh (mỗi cột cộng lại 100%)."""
    o = lines.drop_duplicates(["channel", "order_id"])
    h = (o.groupby([o["order_datetime"].dt.hour, "channel"], observed=True).size().unstack("channel")
         .reindex(index=range(24), columns=groups).fillna(0))
    return h.div(h.sum(axis=0).replace(0, np.nan), axis=1) * 100


# ----------------------------------------------------------------------------- khách hàng
def add_customer_history(orders: pd.DataFrame) -> pd.DataFrame:
    """Thêm vào từng dòng đơn thành công có mã khách: cust_seq (thứ tự đơn của khách, 1 = đơn đầu tiên),
    first_date (ngày đơn đầu) và prev_gap (số ngày từ đơn trước). Tính trên toàn bộ lịch sử, không theo bộ lọc."""
    ok = success(orders)
    ok = ok[ok["customer_id"].notna()]
    heads = (ok.drop_duplicates(["channel", "order_id"])[["channel", "order_id", "customer_id", "order_datetime",
                                                          "order_date"]]
             .sort_values(["customer_id", "order_datetime", "order_id"], kind="stable"))
    g = heads.groupby("customer_id", sort=False)
    heads["cust_seq"] = g.cumcount() + 1
    heads["first_date"] = g["order_date"].transform("min")
    heads["prev_gap"] = (heads["order_date"] - g["order_date"].shift(1)).dt.days
    cols = ["channel", "order_id", "cust_seq", "first_date", "prev_gap"]
    out = orders.drop(columns=[c for c in cols[2:] if c in orders.columns])
    out = out.merge(heads[cols], on=["channel", "order_id"], how="left", sort=False)
    out.loc[~out["status"].isin(SUCCESS_STATUSES), cols[2:]] = np.nan
    out["channel"] = pd.Categorical(out["channel"], categories=CHANNEL_ORDER)
    return out


def _known(lines: pd.DataFrame) -> pd.DataFrame:
    ok = success(lines)
    return ok[ok["customer_id"].notna()]


def customer_kpis(lines: pd.DataFrame) -> dict:
    ok = success(lines)
    known = ok[ok["customer_id"].notna()]
    heads = known.drop_duplicates(["channel", "order_id"])
    n = int(heads["customer_id"].nunique())
    new = int(heads.loc[heads["cust_seq"] == 1, "customer_id"].nunique())
    rev, rev_known = float(ok["amount"].sum()), float(known["amount"].sum())
    return {
        "customers": n,
        "new": new,
        "new_share": new / n if n else np.nan,
        "repeat_share": float((heads.groupby("customer_id").size() >= 2).mean()) if n else np.nan,
        "returning_rev_share": float(known.loc[known["cust_seq"] > 1, "amount"].sum()) / rev_known if rev_known else np.nan,
        "orders_per_customer": len(heads) / n if n else np.nan,
        "rev_per_customer": rev_known / n if n else np.nan,
        "gap_median": float(heads.loc[heads["cust_seq"] > 1, "prev_gap"].median()) if n else np.nan,
        "coverage": rev_known / rev if rev else np.nan,
    }


CUSTOMER_TYPES = ["Khách mới", "Khách quay lại", "Không có mã khách"]


def new_vs_returning(lines: pd.DataFrame, p: Period, grain: str) -> pd.DataFrame:
    """Doanh thu thuần theo kỳ trọn vẹn, tách khách mới (đơn đầu tiên) / khách quay lại / không có mã khách."""
    ok = success(lines)
    kind = np.where(ok["customer_id"].isna(), CUSTOMER_TYPES[2],
                    np.where(ok["cust_seq"] == 1, CUSTOMER_TYPES[0], CUSTOMER_TYPES[1]))
    wide = series_by(ok.assign(_kind=kind), "order_date", "amount", "_kind", CUSTOMER_TYPES, p, grain)
    return wide.loc[:, (wide.sum(axis=0) > 0) | (wide.columns != CUSTOMER_TYPES[2])]


def _month_index(later: pd.Series, first: pd.Series) -> pd.Series:
    return (later.dt.year - first.dt.year) * 12 + (later.dt.month - first.dt.month)


def last_full_month(data_end: pd.Timestamp) -> pd.Timestamp:
    month = data_end.to_period("M").to_timestamp()
    return month if data_end == data_end + pd.offsets.MonthEnd(0) else month - pd.DateOffset(months=1)


def cohort_retention(lines: pd.DataFrame, history: pd.DataFrame, data_end: pd.Timestamp,
                     max_months: int = 11) -> tuple[pd.DataFrame, pd.Series]:
    """Cohort theo tháng mua đầu: khách có đơn đầu tiên nằm trong `lines` (đã lọc theo kỳ, kênh, sản phẩm...).
    Ô (cohort, k) = % khách của cohort có ít nhất một đơn thành công (bất kỳ sản phẩm) ở tháng thứ k sau tháng
    mua đầu. Chỉ tính các tháng đã trọn vẹn tính đến ngày dữ liệu cuối; ô chưa quan sát được để trống."""
    first = _known(lines)
    first = first.loc[first["cust_seq"] == 1].drop_duplicates("customer_id")[["customer_id", "order_date"]]
    if first.empty:
        return pd.DataFrame(), pd.Series(dtype=int)
    first["cohort"] = first["order_date"].dt.to_period("M").dt.to_timestamp()
    hist = _known(history)
    hist = hist[hist["customer_id"].isin(first["customer_id"])].drop_duplicates(["channel", "order_id"])
    hist = hist.merge(first[["customer_id", "cohort"]], on="customer_id")
    hist["k"] = _month_index(hist["order_date"], hist["cohort"])
    active = hist.groupby(["cohort", "k"])["customer_id"].nunique().unstack("k")
    size = first.groupby("cohort")["customer_id"].nunique()
    rate = active.reindex(index=size.index, columns=range(max_months + 1)).div(size, axis=0)
    last = last_full_month(data_end)
    for c in rate.index:
        observable = (last.year - c.year) * 12 + (last.month - c.month)
        seen = [k for k in rate.columns if k <= observable]
        rate.loc[c, seen] = rate.loc[c, seen].fillna(0.0)       # đã quan sát mà không ai mua = 0%
        rate.loc[c, [k for k in rate.columns if k > observable]] = np.nan
    rate = rate.dropna(axis=0, how="all").dropna(axis=1, how="all")
    return rate, size.reindex(rate.index)


def repeat_within(lines: pd.DataFrame, history: pd.DataFrame, data_end: pd.Timestamp, groups: list[str],
                  days: int = 90) -> pd.DataFrame:
    """Tỷ lệ khách mới quay lại mua đơn thứ hai trong `days` ngày, theo kênh. Chỉ xét khách có đơn đầu trong
    `lines` và cách ngày dữ liệu cuối ít nhất `days` ngày (đã đủ thời gian quan sát)."""
    first = _known(lines)
    first = first.loc[first["cust_seq"] == 1].drop_duplicates("customer_id")[["customer_id", "channel", "order_date"]]
    first = first[first["order_date"] <= data_end - pd.Timedelta(days=days)]
    hist = _known(history)
    second = (hist.loc[hist["cust_seq"] == 2].drop_duplicates("customer_id").set_index("customer_id")["order_date"])
    gap = (first["customer_id"].map(second) - first["order_date"]).dt.days
    first = first.assign(repeat=gap.le(days).fillna(False))
    g = first.groupby("channel", observed=True).agg(eligible=("customer_id", "size"), repeaters=("repeat", "sum"))
    g = g.reindex([c for c in groups if c in g.index])
    g["rate"] = g["repeaters"] / g["eligible"].replace(0, np.nan)
    return g


GAP_BIN = 7


def gap_distribution(lines: pd.DataFrame, max_days: int = 182) -> pd.DataFrame:
    """Số đơn quay lại theo khoảng cách (tuần) từ đơn trước của cùng khách."""
    heads = _known(lines).drop_duplicates(["channel", "order_id"])
    gaps = heads.loc[heads["cust_seq"] > 1, "prev_gap"].dropna()
    edges = np.arange(0, max_days + GAP_BIN, GAP_BIN)
    counts, _ = np.histogram(gaps.clip(upper=max_days - 1), bins=edges)
    return pd.DataFrame({"start": edges[:-1], "orders": counts})


SEGMENTS = [  # (tên, gợi ý hành động)
    ("Khách VIP", "Mua ≥ 4 đơn, gần nhất trong 60 ngày · ưu tiên quà tặng, ra mắt sản phẩm mới"),
    ("Trung thành", "Mua ≥ 2 đơn, gần nhất trong 90 ngày · mời tham gia tích điểm, combo dùng dài ngày"),
    ("Mới mua lần đầu", "1 đơn trong 45 ngày qua · nhắc mua lại đúng chu kỳ dùng hết sản phẩm"),
    ("Cần chăm sóc", "Mua ≥ 2 đơn nhưng 90–180 ngày chưa quay lại · gửi ưu đãi giữ chân"),
    ("Mua một lần", "1 đơn, đã hơn 45 ngày · khảo sát lý do, ưu đãi đơn thứ hai"),
    ("Đã rời bỏ", "Từng mua ≥ 2 đơn, hơn 180 ngày chưa quay lại · chiến dịch kéo lại hoặc bỏ qua"),
]
SEGMENT_NAMES = [s for s, _ in SEGMENTS]


def rfm(lines: pd.DataFrame, history: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    """Phân khúc khách có mua trong `lines` theo lần mua gần nhất (R), số đơn (F), doanh thu (M) tính đến `end`."""
    base = _known(lines)["customer_id"].unique()
    hist = _known(history)
    hist = hist[hist["customer_id"].isin(base) & (hist["order_date"] <= end)]
    c = hist.groupby("customer_id").agg(channel=("channel", "first"), last=("order_date", "max"),
                                        orders=("order_id", "nunique"), rev=("amount", "sum"))
    c["recency"] = (end - c["last"]).dt.days
    f, r = c["orders"], c["recency"]
    seg = np.select([(f >= 4) & (r <= 60), (f >= 2) & (r <= 90), (f == 1) & (r <= 45),
                     (f >= 2) & (r <= 180), f == 1],
                    SEGMENT_NAMES[:5], default=SEGMENT_NAMES[5])
    c["segment"] = pd.Categorical(seg, categories=SEGMENT_NAMES)
    return c


def segment_summary(c: pd.DataFrame) -> pd.DataFrame:
    g = c.groupby("segment", observed=False).agg(customers=("rev", "size"), rev=("rev", "sum"),
                                                 orders=("orders", "mean"), recency=("recency", "median"))
    g["cust_share"] = g["customers"] / max(g["customers"].sum(), 1)
    g["rev_share"] = g["rev"] / (g["rev"].sum() or np.nan)
    return g


def clv_curve(lines: pd.DataFrame, history: pd.DataFrame, data_end: pd.Timestamp, groups: list[str],
              max_months: int = 9, min_customers: int = 30) -> pd.DataFrame:
    """Doanh thu tích lũy bình quân mỗi khách sau k tháng kể từ đơn đầu (k = 0 là tháng mua đầu), theo kênh.
    Mỗi điểm chỉ tính khách đã đủ k tháng quan sát, để khách mới gần đây không kéo đường đi xuống."""
    first = _known(lines)
    first = first.loc[first["cust_seq"] == 1].drop_duplicates("customer_id")[["customer_id", "channel", "first_date"]]
    hist = _known(history)
    hist = hist[hist["customer_id"].isin(first["customer_id"])]
    hist = hist.assign(k=_month_index(hist["order_date"], hist["first_date"]))
    rev = hist.groupby(["customer_id", "k"])["amount"].sum().unstack("k").reindex(columns=range(max_months + 1))
    cum = rev.fillna(0.0).cumsum(axis=1)
    last = last_full_month(data_end)
    first = first.set_index("customer_id")
    observed = _month_index(pd.Series(last, index=first.index), first["first_date"].dt.to_period("M").dt.to_timestamp())
    out = {}
    for ch in groups:
        ids = first.index[first["channel"] == ch]
        if len(ids) == 0:
            continue
        vals = []
        for k in range(max_months + 1):
            ok_ids = ids[observed.loc[ids] >= k]
            vals.append(float(cum.loc[ok_ids, k].mean()) if len(ok_ids) >= min_customers else np.nan)
        out[ch] = vals
    return pd.DataFrame(out, index=range(max_months + 1))


# ----------------------------------------------------------------------------- lợi nhuận
def profit_lines(lines: pd.DataFrame, fee_rates: dict) -> pd.DataFrame:
    """Dòng đơn thành công kèm giá vốn, phí sàn & thanh toán và lợi nhuận gộp (trước quảng cáo)."""
    ok = success(lines)
    cogs = ok["quantity"] * ok["cost_price"]
    fees = ok["amount"] * ok["channel"].astype(str).map(fee_rates).astype(float).fillna(0.0)
    return ok.assign(cogs=cogs, fees=fees, gross=ok["amount"] - cogs - fees)


def ads_by_channel(ads: pd.DataFrame, rev_all: pd.Series) -> pd.Series:
    """Chi phí quảng cáo theo kênh đích; chiến dịch 'Nhiều kênh' chia theo tỷ trọng doanh thu thuần các kênh."""
    direct = ads.groupby("target_channel")["spend"].sum()
    multi = float(direct.get(MULTI_CHANNEL, 0.0))
    rev = rev_all.reindex(CHANNEL_ORDER).fillna(0.0)
    share = rev / rev.sum() if rev.sum() else pd.Series(1 / len(CHANNEL_ORDER), index=CHANNEL_ORDER)
    return direct.reindex(CHANNEL_ORDER).fillna(0.0) + multi * share


def channel_pnl(lines: pd.DataFrame, lines_all: pd.DataFrame, ads: pd.DataFrame, fee_rates: dict) -> pd.DataFrame:
    """Lãi lỗ theo kênh của phần dữ liệu đang lọc. Chi phí quảng cáo của kênh được chia cho phần đang lọc theo
    tỷ trọng doanh thu (vd. lọc 1 danh mục chiếm 30% doanh thu Shopee thì nhận 30% chi phí QC của Shopee)."""
    pl_ = profit_lines(lines, fee_rates)
    g = pl_.groupby("channel", observed=True).agg(rev=("amount", "sum"), cogs=("cogs", "sum"), fees=("fees", "sum"),
                                                 gross=("gross", "sum"))
    g["orders"] = order_level(pl_).groupby("channel", observed=True).size()
    rev_all = success(lines_all).groupby("channel", observed=True)["amount"].sum()
    alloc = ads_by_channel(ads, rev_all)
    part = (g["rev"] / rev_all.reindex(g.index).replace(0, np.nan)).fillna(0.0)
    g["ads"] = alloc.reindex(g.index).fillna(0.0) * part
    g["contrib"] = g["gross"] - g["ads"]
    g = g.reindex([c for c in CHANNEL_ORDER if c in g.index])
    g["gross_margin"] = g["gross"] / g["rev"].replace(0, np.nan)
    g["contrib_margin"] = g["contrib"] / g["rev"].replace(0, np.nan)
    g["poas"] = g["gross"] / g["ads"].replace(0, np.nan)
    g["ads_per_order"] = g["ads"] / g["orders"].replace(0, np.nan)
    g["gross_per_order"] = g["gross"] / g["orders"].replace(0, np.nan)
    return g


def pnl_total(cp: pd.DataFrame) -> dict:
    t = cp[["rev", "cogs", "fees", "gross", "ads", "contrib", "orders"]].sum()
    rev = float(t["rev"]) or np.nan
    return {**{k: float(v) for k, v in t.items()}, "gross_margin": t["gross"] / rev, "contrib_margin": t["contrib"] / rev,
            "poas": t["gross"] / t["ads"] if t["ads"] else np.nan}


def monthly_contrib_margin(lines: pd.DataFrame, lines_all: pd.DataFrame, ads: pd.DataFrame, fee_rates: dict,
                           p: Period, groups: list[str]) -> pd.DataFrame:
    """Biên lợi nhuận đóng góp (sau quảng cáo) theo tháng trọn vẹn, từng kênh."""
    months = complete_months(p)
    out = pd.DataFrame(index=months, columns=groups, dtype=float)
    for m in months:
        mp = Period(m, m + pd.offsets.MonthEnd(0))
        cp = channel_pnl(filter_lines(lines, mp), filter_lines(lines_all, mp), ads[ads["date"].between(mp.start, mp.end)],
                         fee_rates)
        for ch in groups:
            if ch in cp.index:
                out.loc[m, ch] = cp.loc[ch, "contrib_margin"]
    return out


def margin_table(lines: pd.DataFrame, fee_rates: dict, key: str) -> pd.DataFrame:
    """Doanh thu, giá vốn, phí và lợi nhuận gộp (trước quảng cáo) theo sản phẩm hoặc danh mục."""
    pl_ = profit_lines(lines, fee_rates)
    g = pl_.groupby(key, observed=True).agg(rev=("amount", "sum"), cogs=("cogs", "sum"), fees=("fees", "sum"),
                                            gross=("gross", "sum"), units=("quantity", "sum"))
    g["margin"] = g["gross"] / g["rev"].replace(0, np.nan)
    g["cogs_share"] = g["cogs"] / g["rev"].replace(0, np.nan)
    return g.sort_values("rev", ascending=False)

