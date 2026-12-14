"""Chỉ số, tổng hợp theo thời gian và định dạng số kiểu Việt Nam."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.pipeline import CHANNEL_ORDER, SUCCESS_STATUSES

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


def product_pairs(lines: pd.DataFrame, top: int = 8) -> pd.DataFrame:
    """Cặp sản phẩm hay xuất hiện cùng một đơn (đơn thành công) — gợi ý combo / bán kèm."""
    from collections import Counter
    from itertools import combinations

    ok = success(lines)
    baskets = ok.groupby(["channel", "order_id"], observed=True)["product_name"].agg(lambda x: sorted(set(x)))
    pair_n, item_n = Counter(), Counter()
    for items in baskets:
        item_n.update(items)
        pair_n.update(combinations(items, 2))
    rows = [{"a": a, "b": b, "orders": n, "share_of_a": n / item_n[a], "share_of_b": n / item_n[b]}
            for (a, b), n in pair_n.most_common(top)]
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
