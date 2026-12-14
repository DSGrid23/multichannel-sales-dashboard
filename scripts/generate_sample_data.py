"""
Sinh dữ liệu MÔ PHỎNG cho bản demo (không phải dữ liệu thật của doanh nghiệp nào).

Mục tiêu là tạo ra các file export "thô" giống thực tế, mỗi kênh một kiểu khác nhau:

  Shopee   Excel theo quý, có dòng tiêu đề thừa phía trên, ngày dd/mm/yyyy, giá dạng "459.000",
           các file chồng lấn vài ngày (gây trùng dòng), SKU lúc viết thường lúc thừa khoảng trắng
  Lazada   CSV, mỗi đơn vị sản phẩm là 1 dòng, SKU kèm hậu tố biến thể, vài dòng thiếu SKU,
           tên tỉnh không dấu
  TikTok   CSV chia 2 nửa năm, tên cột ngày giờ đổi giữa 2 file, ngày kiểu Mỹ mm/dd/yyyy AM/PM,
           tiền dạng "918,000", có dòng trùng, tên tỉnh cũ/mới lẫn lộn
  Website  CSV, ngày ISO có múi giờ, tỉnh theo danh sách 63 tỉnh cũ, có đơn test
  Ads      Excel 3 sheet (Facebook / Google / TikTok), mỗi sheet một kiểu cột,
           sheet Google có dòng tiêu đề thừa và dòng tổng cuối bảng

Ngoài ra sinh thư mục sample_updates/ chứa dữ liệu 01–13/12/2026 để thử tính năng cập nhật
(file Shopee mới chồng lấn 5 ngày cuối tháng 11 và mang trạng thái đơn đã cập nhật).

Chạy:  python scripts/generate_sample_data.py
"""
from __future__ import annotations

import string
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MASTER = ROOT / "data" / "master"
UPDATES = ROOT / "sample_updates"

SEED = 2026
START, END = date(2026, 1, 1), date(2026, 11, 30)
UPD_START, UPD_END = date(2026, 12, 1), date(2026, 12, 13)
TET = date(2026, 2, 17)
BLACK_FRIDAY = date(2026, 11, 27)

rng = np.random.default_rng(SEED)

PRODUCTS = pd.read_csv(MASTER / "products.csv")
PROVINCES = pd.read_csv(MASTER / "provinces.csv")
SKUS = PRODUCTS["sku"].tolist()
NAME = dict(zip(PRODUCTS["sku"], PRODUCTS["product_name"]))
CAT = dict(zip(PRODUCTS["sku"], PRODUCTS["category"]))
LIST_PRICE = dict(zip(PRODUCTS["sku"], PRODUCTS["list_price"]))
OLD_TO_NEW = dict(zip(PROVINCES["ten_tinh_cu"], PROVINCES["ten_tinh_moi"]))
HCM = "TP. Hồ Chí Minh"

# Tỷ trọng đơn theo tỉnh (cũ) — ước lượng cho mục đích mô phỏng
PROVINCE_WEIGHT = {
    HCM: 24, "Hà Nội": 22, "Bình Dương": 5, "Đồng Nai": 4, "Hải Phòng": 3, "Đà Nẵng": 3,
    "Cần Thơ": 2, "Bà Rịa - Vũng Tàu": 2, "Long An": 1.5, "Bắc Ninh": 1.5, "Khánh Hòa": 1.5,
    "Hải Dương": 1.2, "Quảng Ninh": 1.2, "Thanh Hóa": 1.2, "Nghệ An": 1.2, "Lâm Đồng": 1.0,
    "Thừa Thiên Huế": 1.0, "Quảng Nam": 1.0, "Bắc Giang": 1.0, "Thái Nguyên": 0.8, "Vĩnh Phúc": 0.8,
    "Nam Định": 0.8, "Thái Bình": 0.7, "Bình Định": 0.8, "Đắk Lắk": 0.8, "Kiên Giang": 0.7,
    "An Giang": 0.7, "Tiền Giang": 0.7, "Gia Lai": 0.6, "Bình Thuận": 0.6,
}
OLD_PROVINCES = PROVINCES["ten_tinh_cu"].tolist()
REGION_OF = dict(zip(PROVINCES["ten_tinh_cu"], PROVINCES["vung"]))
BASE_PROV_W = np.array([PROVINCE_WEIGHT.get(p, 0.3) for p in OLD_PROVINCES])
# Mỗi kênh mạnh ở vùng khác nhau (mô phỏng): Lazada mạnh miền Bắc, TikTok mạnh miền Nam/Trung, Website ở 2 thành phố lớn
CHANNEL_REGION_BIAS = {
    "Shopee": {},
    "Lazada": {"Miền Bắc": 1.45, "Miền Trung": 1.1},
    "TikTok Shop": {"Miền Nam": 1.35, "Miền Trung": 1.3},
    "Website": {"_big": 1.9},
}


def province_probs(channel: str) -> np.ndarray:
    bias = CHANNEL_REGION_BIAS.get(channel, {})
    w = BASE_PROV_W.copy()
    for i, p in enumerate(OLD_PROVINCES):
        w[i] *= bias.get(REGION_OF[p], 1.0)
        if p in ("TP. Hồ Chí Minh", "Hà Nội"):
            w[i] *= bias.get("_big", 1.0)
    return w / w.sum()

CHANNELS = {
    "Shopee":      dict(base=36, growth=0.010, cancel=0.060, ret=0.025, mega=3.2, payday=1.4),
    "Lazada":      dict(base=15, growth=-0.012, cancel=0.070, ret=0.030, mega=2.8, payday=1.3),
    "TikTok Shop": dict(base=9, growth=0.085, cancel=0.100, ret=0.045, mega=3.6, payday=1.3),
    "Website":     dict(base=6, growth=0.020, cancel=0.035, ret=0.015, mega=1.3, payday=1.0),
}
CATEGORY_BIAS = {
    "Shopee": {},
    "Lazada": {"Chăm sóc tóc": 1.4, "Chăm sóc cơ thể": 1.3},
    "TikTok Shop": {"Trang điểm": 2.2, "Combo & Quà tặng": 0.6},
    "Website": {"Combo & Quà tặng": 2.5, "Trang điểm": 0.7},
}
BASE_POP = {
    "SK01": 1.6, "SK02": 1.0, "SK03": 1.3, "SK04": 1.0, "SK05": 1.8, "SK06": 0.8,
    "HC01": 1.2, "HC02": 0.9, "HC03": 0.6, "BD01": 1.3, "BD02": 0.7, "BD03": 0.8,
    "MK01": 1.4, "MK02": 0.9, "MK03": 0.8, "GS01": 0.5, "GS02": 0.2, "GS03": 0.4,
}
HOURS = np.array([3, 2, 1, 1, 1, 1, 2, 3, 4, 5, 5, 5, 6, 5, 5, 5, 5, 6, 7, 8, 9, 10, 9, 6], dtype=float)
HOURS /= HOURS.sum()


def _hours(boost: dict) -> np.ndarray:
    h = HOURS.copy()
    for (a, b), m in boost.items():
        h[a:b + 1] *= m
    return h / h.sum()


# Thói quen mua khác nhau giữa các kênh (mô phỏng, không phải số liệu thị trường)
CHANNEL_HOURS = {
    "Shopee": _hours({(0, 0): 1.3, (12, 13): 1.15}),                   # săn sale nửa đêm, nghỉ trưa
    "Lazada": _hours({(9, 11): 1.3, (14, 16): 1.25}),                  # giờ hành chính
    "TikTok Shop": _hours({(19, 23): 1.9, (12, 13): 1.2, (7, 11): 0.7}),  # livestream buổi tối
    "Website": _hours({(8, 17): 1.45, (21, 23): 0.75}),                # khách mua theo kế hoạch, giờ làm việc
}
CHANNEL_BASKET = {  # xác suất đơn có 1 / 2 / 3 dòng sản phẩm
    "Shopee": [0.68, 0.23, 0.09], "Lazada": [0.70, 0.22, 0.08],
    "TikTok Shop": [0.82, 0.14, 0.04], "Website": [0.50, 0.31, 0.19],
}
CHANNEL_PRICE = {  # giá bán ngày thường so với giá niêm yết
    "Shopee": (0.88, 1.0), "Lazada": (0.88, 1.0), "TikTok Shop": (0.80, 0.95), "Website": (0.93, 1.0),
}
ALNUM = np.array(list(string.ascii_uppercase + string.digits))


# ----------------------------------------------------------------------------- mô hình nhu cầu
def is_double_day(d: date) -> bool:
    return d.month == d.day  # 1.1, 2.2, ... 12.12


def in_tet_break(d: date) -> bool:
    return TET - timedelta(days=4) <= d <= TET + timedelta(days=4)


def months_since_start(d: date) -> float:
    return (d - START).days / 30.44


def day_multiplier(d: date, channel: str, cfg: dict) -> float:
    m = 1.0
    marketplace = channel != "Website"
    if d.weekday() >= 5:
        m *= 1.08 if marketplace else 0.95
    if TET - timedelta(days=28) <= d <= TET - timedelta(days=5):
        m *= 1.35                       # mua sắm trước Tết
    elif in_tet_break(d):
        m *= 0.35                       # nghỉ Tết, vận chuyển gần như dừng
    elif TET + timedelta(days=5) <= d <= TET + timedelta(days=11):
        m *= 0.8
    if is_double_day(d) and not in_tet_break(d):
        big = 1.5 if d.month in (11, 12) else 1.0
        m *= cfg["mega"] * big if marketplace else 1.3
    elif marketplace and is_double_day(d + timedelta(days=1)):
        m *= 0.85                       # khách để giỏ hàng chờ sale
    elif marketplace and is_double_day(d - timedelta(days=1)):
        m *= 1.3
    if d.day == 25:
        m *= cfg["payday"]
    if d == BLACK_FRIDAY:
        m *= 3.0 if channel == "Website" else 1.6
    elif channel == "Website" and BLACK_FRIDAY < d <= BLACK_FRIDAY + timedelta(days=3):
        m *= 1.5
    return m


_weight_cache: dict = {}


def sku_weights(channel: str, d: date) -> np.ndarray:
    pre_tet = d <= TET - timedelta(days=5) and d.year == 2026
    key = (channel, pre_tet, d.month == 11)
    if key not in _weight_cache:
        w = np.array([BASE_POP[s] * CATEGORY_BIAS[channel].get(CAT[s], 1.0) for s in SKUS])
        for i, s in enumerate(SKUS):
            if s == "GS02":
                w[i] *= 10 if pre_tet else 0.15
            elif CAT[s] == "Combo & Quà tặng" and pre_tet:
                w[i] *= 2.0
            if d.month == 11 and CAT[s] == "Combo & Quà tặng":
                w[i] *= 1.5
        _weight_cache[key] = w / w.sum()
    return _weight_cache[key]


def unit_price(sku: str, channel: str, d: date) -> int:
    lp = LIST_PRICE[sku]
    if channel != "Website" and is_double_day(d):
        f = rng.uniform(0.70, 0.85)
    elif channel == "Website" and (d == BLACK_FRIDAY or is_double_day(d)):
        f = rng.uniform(0.75, 0.85)
    else:
        f = rng.uniform(*CHANNEL_PRICE[channel])
    return int(round(lp * f / 1000) * 1000)


def draw_status(cfg: dict, d: date, data_end: date, double: bool) -> str:
    if rng.random() < cfg["cancel"] * (1.3 if double else 1.0):
        return "cancel"
    if (data_end - d).days <= 4 and rng.random() < 0.75:
        return "transit"                # đơn mấy ngày cuối kỳ vẫn đang giao
    if rng.random() < cfg["ret"]:
        return "return"
    return "done"


class OrderIds:
    def __init__(self):
        self.lazada, self.tiktok, self.website = 0, 0, 0

    def __call__(self, channel: str, d: date) -> str:
        if channel == "Shopee":
            return f"{d:%y%m%d}" + "".join(rng.choice(ALNUM, 8))
        if channel == "Lazada":
            self.lazada += int(rng.integers(1, 40))
            return str(410_200_000_000_000 + self.lazada)
        if channel == "TikTok Shop":
            self.tiktok += int(rng.integers(1, 900))
            return str(576_400_000_000_000_000 + self.tiktok)
        self.website += 1
        return f"#{100_000 + self.website}"


def gen_orders(channel: str, d0: date, d1: date, data_end: date, ids: OrderIds) -> pd.DataFrame:
    cfg = CHANNELS[channel]
    prov_p = province_probs(channel)
    rows = []
    d = d0
    while d <= d1:
        lam = (cfg["base"] * (1 + cfg["growth"]) ** months_since_start(d)
               * day_multiplier(d, channel, cfg) * rng.lognormal(0, 0.12))
        weights = sku_weights(channel, d)
        double = is_double_day(d)
        for _ in range(rng.poisson(lam)):
            hour = 0 if (double and rng.random() < 0.25) else int(rng.choice(24, p=CHANNEL_HOURS[channel]))
            ts = datetime(d.year, d.month, d.day, hour, int(rng.integers(60)), int(rng.integers(60)))
            oid = ids(channel, d)
            status = draw_status(cfg, d, data_end, double)
            old_prov = OLD_PROVINCES[int(rng.choice(len(OLD_PROVINCES), p=prov_p))]
            tag = "khach-quen" if rng.random() < 0.12 else ""
            n_lines = int(rng.choice([1, 2, 3], p=CHANNEL_BASKET[channel]))
            for sku in rng.choice(SKUS, size=n_lines, replace=False, p=weights):
                qty = int(rng.choice([1, 2, 3], p=[0.85, 0.12, 0.03]))
                rows.append((channel, oid, ts, sku, qty, unit_price(sku, channel, d), status, old_prov, tag))
        d += timedelta(days=1)
    df = pd.DataFrame(rows, columns=["channel", "order_id", "ts", "sku", "qty", "unit_price",
                                     "status", "old_province", "tag"])
    df["new_province"] = df["old_province"].map(OLD_TO_NEW)
    return df


def add_test_orders(df: pd.DataFrame, d0: date, d1: date, n: int, ids: OrderIds) -> pd.DataFrame:
    days = (d1 - d0).days
    rows = []
    for _ in range(n):
        d = d0 + timedelta(days=int(rng.integers(days + 1)))
        ts = datetime(d.year, d.month, d.day, int(rng.integers(9, 18)), int(rng.integers(60)), 0)
        rows.append(("Website", ids("Website", d), ts, str(rng.choice(SKUS)), 1, 1000, "done",
                     "Hà Nội", "test", "Hà Nội"))
    test = pd.DataFrame(rows, columns=list(df.columns))
    return pd.concat([df, test]).sort_values("ts", kind="stable").reset_index(drop=True)


# ----------------------------------------------------------------------------- hiển thị kiểu từng kênh
def ascii_vn(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("đ", "d").replace("Đ", "D")


def messy_sku(sku: str) -> str:
    r = rng.random()
    if r < 0.05:
        return sku.lower()
    if r < 0.08:
        return f" {sku} "
    return sku


def render_shopee(lines: pd.DataFrame) -> pd.DataFrame:
    status = {"done": "Hoàn thành", "transit": "Đang giao", "cancel": "Đã hủy", "return": "Trả hàng/Hoàn tiền"}

    def province(p: str) -> str:
        return "Hồ Chí Minh" if p == HCM and rng.random() < 0.15 else p

    return pd.DataFrame({
        "Mã đơn hàng": lines["order_id"],
        "Ngày đặt hàng": lines["ts"].dt.strftime("%d/%m/%Y %H:%M"),
        "Trạng Thái Đơn Hàng": lines["status"].map(status),
        "SKU phân loại hàng": lines["sku"].map(messy_sku),
        "Tên sản phẩm": lines["sku"].map(NAME),
        "Số lượng": lines["qty"],
        "Giá ưu đãi": lines["unit_price"].map(lambda v: f"{v:,}".replace(",", ".")),
        "Tỉnh/Thành phố": lines["new_province"].map(province),
    })


def render_lazada(lines: pd.DataFrame, start_item_id: int) -> pd.DataFrame:
    status = {"done": "delivered", "transit": "shipped", "cancel": "canceled", "return": "returned"}
    variant = {s: ["STD", "V1", "V2"][i % 3] for i, s in enumerate(SKUS)}
    units = lines.loc[lines.index.repeat(lines["qty"])].reset_index(drop=True)
    seller_sku = units["sku"].map(lambda s: f"{s}-{variant[s]}")
    seller_sku[rng.random(len(units)) < 0.02] = ""          # thiếu SKU
    city = units["new_province"].map(lambda p: ascii_vn(p.replace("TP. ", "")))
    return pd.DataFrame({
        "Order Number": units["order_id"],
        "Order Item Id": [str(start_item_id + i) for i in range(len(units))],
        "Created at": units["ts"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "Seller SKU": seller_sku,
        "Item Name": units["sku"].map(NAME),
        "Paid Price": units["unit_price"].map(lambda v: f"{v:.2f}"),
        "Status": units["status"].map(status),
        "Shipping City": city,
    })


def render_tiktok(lines: pd.DataFrame, date_col: str) -> pd.DataFrame:
    status = {"done": "Completed", "transit": "In transit", "cancel": "Canceled", "return": "Returned"}

    def province(row) -> str:
        old, new = row.old_province, row.new_province
        if old != new and rng.random() < 0.15:
            return old                                       # địa chỉ khách còn lưu tên tỉnh cũ
        if new == HCM:
            return str(rng.choice(["Ho Chi Minh City", "Thành phố Hồ Chí Minh", "TP.HCM"]))
        if new == "Hà Nội":
            return str(rng.choice(["Hanoi", "Hà Nội"]))
        return new

    lines = lines.sort_values("ts", ascending=False, kind="stable")
    out = pd.DataFrame({
        "Order ID": lines["order_id"],
        "Order Status": lines["status"].map(status),
        "Seller SKU": lines["sku"],
        "Product Name": lines["sku"].map(NAME),
        "Quantity": lines["qty"],
        "SKU Subtotal After Discount": (lines["unit_price"] * lines["qty"]).map(lambda v: f"{v:,}"),
        date_col: lines["ts"].dt.strftime("%m/%d/%Y %I:%M:%S %p"),
        "Province": [province(r) for r in lines.itertuples()],
        "_ts": lines["ts"],
    })
    dupes = out.sample(frac=0.01, random_state=int(rng.integers(1_000_000)))
    out = pd.concat([out, dupes]).sort_values("_ts", ascending=False, kind="stable")
    return out.drop(columns="_ts")


def render_website(lines: pd.DataFrame) -> pd.DataFrame:
    status = {"done": "paid", "transit": "pending", "cancel": "voided", "return": "refunded"}

    def province(p: str) -> str:
        if rng.random() < 0.01:
            return ""
        if p == HCM:
            return str(rng.choice(["TP Hồ Chí Minh", "Hồ Chí Minh", "HCM"]))
        return p

    return pd.DataFrame({
        "order_id": lines["order_id"],
        "created_at": lines["ts"].dt.strftime("%Y-%m-%dT%H:%M:%S+07:00"),
        "sku": lines["sku"],
        "product_title": lines["sku"].map(NAME),
        "quantity": lines["qty"],
        "line_total": lines["unit_price"] * lines["qty"],
        "financial_status": lines["status"].map(status),
        "shipping_province": lines["old_province"].map(province),
        "tags": lines["tag"],
    })


# ----------------------------------------------------------------------------- quảng cáo
PLATFORMS = {
    "Facebook Ads": dict(base=3.0e6, growth=0.010, cpm=45_000, ctr=0.013, roas=3.0,
                         campaigns={"FB_Conversion_Website": 0.35, "FB_Catalog_Shopee": 0.45, "FB_Retargeting": 0.20}),
    "Google Ads": dict(base=2.0e6, growth=0.000, cpm=60_000, ctr=0.045, roas=4.6,
                       campaigns={"GG_Search_Brand": 0.30, "GG_Shopping": 0.45, "GG_PMax": 0.25}),
    "TikTok Ads": dict(base=1.2e6, growth=0.080, cpm=25_000, ctr=0.010, roas=5.2,
                       campaigns={"TT_VideoShopping": 0.60, "TT_LiveShopping": 0.40}),
}


def ads_multiplier(d: date, platform: str) -> float:
    m = 1.0
    if TET - timedelta(days=28) <= d <= TET - timedelta(days=5):
        m *= 1.3
    elif in_tet_break(d):
        m *= 0.4
    if is_double_day(d) and not in_tet_break(d):
        m *= 3.0 if d.month in (11, 12) else 2.2
    elif is_double_day(d + timedelta(days=1)):
        m *= 1.6
    if d == BLACK_FRIDAY and platform != "TikTok Ads":
        m *= 2.0
    return m


def gen_ads(d0: date, d1: date) -> pd.DataFrame:
    rows = []
    d = d0
    while d <= d1:
        for pf, cfg in PLATFORMS.items():
            total = cfg["base"] * (1 + cfg["growth"]) ** months_since_start(d) * ads_multiplier(d, pf)
            for camp, share in cfg["campaigns"].items():
                spend = round(total * share * rng.lognormal(0, 0.15))
                impr = int(spend / cfg["cpm"] * 1000 * rng.lognormal(0, 0.1))
                clicks = int(impr * cfg["ctr"] * rng.lognormal(0, 0.1))
                boost = 1.25 if is_double_day(d) else 1.0
                conv = round(spend * cfg["roas"] * boost * rng.lognormal(0, 0.25), 2)
                rows.append((pf, d, camp, spend, impr, clicks, conv))
        d += timedelta(days=1)
    return pd.DataFrame(rows, columns=["platform", "date", "campaign", "spend", "impr", "clicks", "conv"])


def write_ads_xlsx(ads: pd.DataFrame, path: Path, d0: date, d1: date) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Facebook Ads"
    ws.append(["Ngày", "Tên chiến dịch", "Số tiền đã chi tiêu (VND)", "Lượt hiển thị",
               "Lượt click (tất cả)", "Giá trị chuyển đổi mua hàng"])
    for r in ads[ads.platform == "Facebook Ads"].itertuples():
        ws.append([r.date, r.campaign, int(r.spend), int(r.impr), int(r.clicks), float(r.conv)])
    for row in ws.iter_rows(min_row=2, max_col=1):
        row[0].number_format = "dd/mm/yyyy"

    ws = wb.create_sheet("Google Ads")
    g = ads[ads.platform == "Google Ads"]
    ws.append(["Campaign report"])
    ws.append([f"{d0:%B %-d, %Y} - {d1:%B %-d, %Y}"])
    ws.append(["Day", "Campaign", "Cost", "Impr.", "Clicks", "Conv. value"])
    for r in g.itertuples():
        ws.append([f"{r.date:%Y-%m-%d}", r.campaign, f"{int(r.spend):,}", int(r.impr), int(r.clicks), float(r.conv)])
    ws.append(["Total: Account", "", f"{int(g.spend.sum()):,}", int(g.impr.sum()), int(g.clicks.sum()),
               round(float(g.conv.sum()), 2)])

    ws = wb.create_sheet("TikTok Ads")
    ws.append(["Date", "Campaign name", "Cost", "Impression", "Clicks", "Total purchase value"])
    for r in ads[ads.platform == "TikTok Ads"].itertuples():
        ws.append([f"{r.date:%d/%m/%Y}", r.campaign, int(r.spend), int(r.impr), int(r.clicks), float(r.conv)])
    wb.save(path)


# ----------------------------------------------------------------------------- ghi file
def write_xlsx_with_title(df: pd.DataFrame, path: Path, titles: list[str]) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Don hang"
    for t in titles:
        ws.append([t])
    ws.append([])
    ws.append(list(df.columns))
    for row in df.astype(object).values.tolist():
        ws.append(row)
    wb.save(path)


def shopee_file(lines: pd.DataFrame, a: date, b: date, folder: Path) -> None:
    part = lines[(lines.ts.dt.date >= a) & (lines.ts.dt.date <= b)]
    titles = ["BÁO CÁO ĐƠN HÀNG - KÊNH SHOPEE",
              f"Từ {a:%d/%m/%Y} đến {b:%d/%m/%Y} · Xuất lúc {b + timedelta(days=1):%d/%m/%Y} 08:15"]
    write_xlsx_with_title(render_shopee(part), folder / f"Shopee_DonHang_{a:%Y-%m-%d}_{b:%Y-%m-%d}.xlsx", titles)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    UPDATES.mkdir(parents=True, exist_ok=True)
    for f in list(RAW.glob("*")) + list(UPDATES.glob("*")):
        if f.suffix.lower() in (".csv", ".xlsx"):
            f.unlink()

    ids = OrderIds()
    base = {ch: gen_orders(ch, START, END, END, ids) for ch in CHANNELS}
    base["Website"] = add_test_orders(base["Website"], START, END, 14, ids)

    # Shopee: 4 file theo quý, chồng lấn vài ngày
    for a, b in [(date(2026, 1, 1), date(2026, 4, 3)), (date(2026, 4, 1), date(2026, 7, 3)),
                 (date(2026, 7, 1), date(2026, 10, 3)), (date(2026, 10, 1), END)]:
        shopee_file(base["Shopee"], a, b, RAW)

    render_lazada(base["Lazada"], 900_000_000_001).to_csv(
        RAW / "Lazada_Orders_2026-01-01_2026-11-30.csv", index=False, encoding="utf-8-sig")

    tk = base["TikTok Shop"]
    h1 = tk[tk.ts < datetime(2026, 7, 1)]
    h2 = tk[tk.ts >= datetime(2026, 7, 1)]
    render_tiktok(h1, "Created Time").to_csv(RAW / "TikTokShop_Orders_H1_2026.csv", index=False)
    render_tiktok(h2, "Order Created Time").to_csv(RAW / "TikTokShop_Orders_H2_2026.csv", index=False)

    render_website(base["Website"]).to_csv(RAW / "Website_Orders_2026.csv", index=False)
    write_ads_xlsx(gen_ads(START, END), RAW / "Ads_Spend_2026-01-01_2026-11-30.xlsx", START, END)

    # ---- dữ liệu cập nhật 01–13/12 ----
    upd = {ch: gen_orders(ch, UPD_START, UPD_END, UPD_END, ids) for ch in CHANNELS}
    upd["Website"] = add_test_orders(upd["Website"], UPD_START, UPD_END, 1, ids)

    # Shopee export lại từ 26/11: đơn "Đang giao" cuối tháng 11 nay đã có kết quả
    tail = base["Shopee"][base["Shopee"].ts >= datetime(2026, 11, 26)].copy()
    transit = tail["status"] == "transit"
    resolved = np.where(rng.random(int(transit.sum())) < 0.95, "done", "return")
    by_order = dict(zip(tail.loc[transit, "order_id"].unique(), resolved))
    tail.loc[transit, "status"] = tail.loc[transit, "order_id"].map(by_order)
    shopee_upd = pd.concat([tail, upd["Shopee"]])
    shopee_file(shopee_upd, date(2026, 11, 26), UPD_END, UPDATES)

    render_lazada(upd["Lazada"], 900_100_000_001).to_csv(
        UPDATES / "Lazada_Orders_2026-12-01_2026-12-13.csv", index=False, encoding="utf-8-sig")
    render_tiktok(upd["TikTok Shop"], "Order Created Time").to_csv(
        UPDATES / "TikTokShop_Orders_2026-12-01_2026-12-13.csv", index=False)
    render_website(upd["Website"]).to_csv(UPDATES / "Website_Orders_2026-12-01_2026-12-13.csv", index=False)
    write_ads_xlsx(gen_ads(UPD_START, UPD_END), UPDATES / "Ads_Spend_2026-12-01_2026-12-13.xlsx",
                   UPD_START, UPD_END)

    for folder in (RAW, UPDATES):
        print(f"\n{folder.relative_to(ROOT)}/")
        for f in sorted(folder.glob("*")):
            print(f"  {f.name:48s} {f.stat().st_size / 1024:8.0f} KB")


if __name__ == "__main__":
    main()
