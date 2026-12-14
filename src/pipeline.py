"""
Pipeline làm sạch & hợp nhất dữ liệu bán hàng đa kênh.

Luồng xử lý
  1. Đọc file CSV/XLSX (mọi sheet), tự tìm dòng tiêu đề nếu file có dòng thừa phía trên
  2. Nhận diện kênh dựa trên tập cột, không phụ thuộc tên file
  3. Ánh xạ cột về schema chuẩn (một trường có thể mang nhiều tên cột qua các phiên bản export)
  4. Làm sạch: ngày giờ, số tiền, SKU, trạng thái, tỉnh/thành (quy về 34 tỉnh/thành mới)
  5. Loại trùng (giữ bản ghi từ file mới nhất → cập nhật trạng thái đơn), loại đơn test,
     gom dòng theo đơn + SKU
  6. Hợp nhất & ghi nhật ký chất lượng dữ liệu

Mã người mua (username, email) được chuẩn hóa rồi mã hóa một chiều (SHA-256 + salt) ngay khi đọc file:
bộ dữ liệu sạch chỉ giữ mã khách đã mã hóa, đủ để tính mua lại / cohort mà không lưu thông tin cá nhân.

Thêm kênh mới = thêm một mục vào ORDER_SOURCES; không cần sửa phần còn lại.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MASTER_DIR = ROOT / "data" / "master"
UPDATE_DIR = ROOT / "sample_updates"
SUPPORTED_SUFFIXES = (".csv", ".xlsx")

CHANNEL_ORDER = ["Shopee", "TikTok Shop", "Lazada", "Website"]
PLATFORM_ORDER = ["Facebook Ads", "Google Ads", "TikTok Ads"]
STATUS_ORDER = ["Hoàn thành", "Đang xử lý", "Đã hủy", "Hoàn trả"]
SUCCESS_STATUSES = ("Hoàn thành", "Đang xử lý")
UNKNOWN = "Không xác định"
MULTI_CHANNEL = "Nhiều kênh"          # chiến dịch quảng cáo phục vụ nhiều kênh: phân bổ theo tỷ trọng doanh thu

# Salt cho mã khách: khi triển khai thật, đặt biến môi trường CUSTOMER_ID_SALT (giữ bí mật, không đổi giữa các lần chạy)
CUSTOMER_ID_SALT = os.environ.get("CUSTOMER_ID_SALT", "multichannel-dashboard-demo")
CUSTOMER_PREFIX = {"Shopee": "SP", "TikTok Shop": "TT", "Lazada": "LZ", "Website": "WEB"}

# ----------------------------------------------------------------------------- cấu hình nguồn
# signature: các cột bắt buộc có để nhận diện nguồn
# fields:    trường chuẩn -> danh sách tên cột có thể gặp (theo thứ tự ưu tiên)
ORDER_SOURCES: dict[str, dict] = {
    "Shopee": {
        "signature": {"Mã đơn hàng", "Trạng Thái Đơn Hàng"},
        "fields": {
            "order_id": ["Mã đơn hàng"],
            "order_datetime": ["Ngày đặt hàng"],
            "customer": ["Người Mua"],
            "status": ["Trạng Thái Đơn Hàng"],
            "sku": ["SKU phân loại hàng"],
            "product_name": ["Tên sản phẩm"],
            "quantity": ["Số lượng"],
            "unit_price": ["Giá ưu đãi"],
            "province": ["Tỉnh/Thành phố"],
        },
        "date_formats": ["%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S"],
        "date_note": "dd/mm/yyyy hh:mm",
        "status_map": {"hoàn thành": "Hoàn thành", "đang giao": "Đang xử lý", "chờ lấy hàng": "Đang xử lý",
                       "đã hủy": "Đã hủy", "trả hàng/hoàn tiền": "Hoàn trả"},
    },
    "Lazada": {
        "signature": {"Order Number", "Seller SKU", "Paid Price"},
        "fields": {
            "order_id": ["Order Number"],
            "line_id": ["Order Item Id"],
            "order_datetime": ["Created at"],
            "customer": ["Customer Email"],
            "sku": ["Seller SKU"],
            "product_name": ["Item Name"],
            "line_amount": ["Paid Price"],
            "status": ["Status"],
            "province": ["Shipping City"],
        },
        "date_formats": ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"],
        "date_note": "yyyy-mm-dd hh:mm:ss",
        "log_date": False,
        "status_map": {"delivered": "Hoàn thành", "shipped": "Đang xử lý", "ready_to_ship": "Đang xử lý",
                       "canceled": "Đã hủy", "returned": "Hoàn trả"},
        "row_per_unit": True,
    },
    "TikTok Shop": {
        "signature": {"Order ID", "SKU Subtotal After Discount"},
        "fields": {
            "order_id": ["Order ID"],
            "order_datetime": ["Created Time", "Order Created Time"],
            "customer": ["Buyer Username"],
            "status": ["Order Status"],
            "sku": ["Seller SKU"],
            "product_name": ["Product Name"],
            "quantity": ["Quantity"],
            "line_amount": ["SKU Subtotal After Discount"],
            "province": ["Province"],
        },
        "date_formats": ["%m/%d/%Y %I:%M:%S %p"],
        "date_note": "kiểu Mỹ mm/dd/yyyy, 12 giờ AM/PM",
        "status_map": {"completed": "Hoàn thành", "delivered": "Hoàn thành", "in transit": "Đang xử lý",
                       "shipped": "Đang xử lý", "canceled": "Đã hủy", "cancelled": "Đã hủy",
                       "returned": "Hoàn trả", "refunded": "Hoàn trả"},
    },
    "Website": {
        "signature": {"order_id", "financial_status"},
        "fields": {
            "order_id": ["order_id"],
            "order_datetime": ["created_at"],
            "customer": ["customer_email", "email"],
            "sku": ["sku"],
            "product_name": ["product_title"],
            "quantity": ["quantity"],
            "line_amount": ["line_total"],
            "status": ["financial_status"],
            "province": ["shipping_province"],
            "tags": ["tags"],
        },
        "date_formats": ["ISO8601"],
        "date_note": "ISO 8601 kèm múi giờ",
        "status_map": {"paid": "Hoàn thành", "pending": "Đang xử lý", "authorized": "Đang xử lý",
                       "voided": "Đã hủy", "refunded": "Hoàn trả", "partially_refunded": "Hoàn trả"},
    },
}

ADS_SOURCES: dict[str, dict] = {
    "Facebook Ads": {
        "signature": {"Tên chiến dịch", "Số tiền đã chi tiêu (VND)"},
        "fields": {"date": ["Ngày"], "campaign": ["Tên chiến dịch"], "spend": ["Số tiền đã chi tiêu (VND)"],
                   "impressions": ["Lượt hiển thị"], "clicks": ["Lượt click (tất cả)"],
                   "conv_value": ["Giá trị chuyển đổi mua hàng"]},
        "date_formats": ["%Y-%m-%d", "%d/%m/%Y"],
    },
    "Google Ads": {
        "signature": {"Campaign", "Impr.", "Cost"},
        "fields": {"date": ["Day"], "campaign": ["Campaign"], "spend": ["Cost"], "impressions": ["Impr."],
                   "clicks": ["Clicks"], "conv_value": ["Conv. value"]},
        "date_formats": ["%Y-%m-%d", "%d/%m/%Y"],
    },
    "TikTok Ads": {
        "signature": {"Campaign name", "Total purchase value"},
        "fields": {"date": ["Date"], "campaign": ["Campaign name"], "spend": ["Cost"],
                   "impressions": ["Impression"], "clicks": ["Clicks"], "conv_value": ["Total purchase value"]},
        "date_formats": ["%d/%m/%Y", "%Y-%m-%d"],
    },
}

_KNOWN_COLUMNS = {c for spec in [*ORDER_SOURCES.values(), *ADS_SOURCES.values()]
                  for cols in spec["fields"].values() for c in cols}


# ----------------------------------------------------------------------------- tiện ích chuỗi
def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.replace("đ", "d").replace("Đ", "D")


def norm_key(value) -> str:
    """'TP. Hồ Chí Minh' -> 'tp ho chi minh'"""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    text = strip_accents(str(value)).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def as_text(series: pd.Series) -> pd.Series:
    """Chuỗi đã strip; ô trống -> None."""
    def conv(v):
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            return None
        s = str(v).strip()
        return s or None
    return series.astype(object).map(conv)


# ----------------------------------------------------------------------------- chuẩn hóa giá trị
def parse_money(series: pd.Series) -> tuple[pd.Series, int]:
    """'1.250.000 ₫', '₫918,000', '459000.00', 1250000 -> 1250000.0
    Trả về (giá trị, số ô phải chuyển từ dạng chuỗi có ký tự/dấu phân cách)."""
    values = series.astype(object)
    is_num = values.map(lambda v: isinstance(v, (int, float, np.integer, np.floating)) and not pd.isna(v))
    out = pd.Series(np.nan, index=values.index, dtype="float64")
    out[is_num] = values[is_num].astype(float)
    text = values[~is_num].map(lambda v: None if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v).strip())
    text = text.dropna()
    if len(text):
        plain = text.str.fullmatch(r"-?\d+")
        cleaned = text.str.replace(r"[^\d.,\-]", "", regex=True)
        decimal = cleaned.str.fullmatch(r"-?\d+[.,]\d{1,2}")      # 459000.00 -> phần thập phân
        cleaned = cleaned.mask(decimal, cleaned.str.replace(",", ".", regex=False))
        cleaned = cleaned.mask(~decimal, cleaned.str.replace(r"[.,]", "", regex=True))  # dấu nghìn
        out[text.index] = pd.to_numeric(cleaned, errors="coerce")
        converted = int((~plain & ~decimal).sum())
    else:
        converted = 0
    return out, converted


def parse_datetime(series: pd.Series, formats: list[str]) -> pd.Series:
    """Đọc ngày giờ theo đúng định dạng của từng nguồn (tránh đảo ngày/tháng)."""
    values = series.astype(object)
    out = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    native = values.map(lambda v: isinstance(v, (datetime, date)))
    if native.any():
        out[native] = pd.to_datetime(values[native].map(pd.Timestamp))
    text = values.where(~native).map(lambda v: str(v).strip() if isinstance(v, str) and v.strip() else None)
    for fmt in formats:
        todo = out.isna() & text.notna()
        if not todo.any():
            break
        if fmt == "ISO8601":
            parsed = pd.to_datetime(text[todo], format="ISO8601", errors="coerce", utc=True)
            parsed = parsed.dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
        else:
            parsed = pd.to_datetime(text[todo], format=fmt, errors="coerce")
        out[todo] = parsed
    return out


def hash_customers(series: pd.Series, channel: str) -> tuple[pd.Series, dict]:
    """Username/email -> mã khách đã mã hóa một chiều ('SP-3f9a2c1b7d0e'). Chuẩn hóa trước (bỏ khoảng trắng,
    chữ thường) để 'Lan.Tran@Mail.com ' và 'lan.tran@mail.com' là cùng một khách. Ô trống -> None."""
    orig = series.astype(object).map(lambda v: v if isinstance(v, str) else None)
    norm = orig.map(lambda v: (re.sub(r"\s+", "", v).lower() or None) if isinstance(v, str) else None)
    prefix = CUSTOMER_PREFIX.get(channel, "KH")
    cache: dict[str, str] = {}

    def one(v):
        if not isinstance(v, str):          # None / NaN (pandas có thể đổi None thành NaN khi map)
            return None
        if v not in cache:
            digest = hashlib.sha256(f"{CUSTOMER_ID_SALT}|{channel}|{v}".encode("utf-8")).hexdigest()[:12]
            cache[v] = f"{prefix}-{digest}"
        return cache[v]

    ids = norm.map(one)
    stats = {"hashed": int(ids.notna().sum()), "missing": int(ids.isna().sum()),
             "normalized": int((norm.notna() & (orig != norm)).sum())}
    return ids, stats


class ProvinceResolver:
    """Quy mọi cách viết tên tỉnh (cũ/mới, có/không dấu, viết tắt) về 34 tỉnh/thành mới."""

    PREFIXES = ("thanh pho ", "tp ", "tinh ")
    SUFFIXES = (" city", " province")
    ALIASES = {"hcm": "ho chi minh", "tphcm": "ho chi minh", "hcmc": "ho chi minh", "sai gon": "ho chi minh",
               "saigon": "ho chi minh", "hanoi": "ha noi", "hn": "ha noi", "danang": "da nang",
               "brvt": "ba ria vung tau", "vung tau": "ba ria vung tau", "daklak": "dak lak",
               "thua thien hue": "hue"}

    def __init__(self, provinces: pd.DataFrame):
        self.region = dict(zip(provinces["ten_tinh_moi"], provinces["vung"]))
        self.lookup: dict[str, str] = {}
        for old, new in zip(provinces["ten_tinh_cu"], provinces["ten_tinh_moi"]):
            self.lookup[self.key(old)] = new
        self.new_keys = {self.key(n) for n in provinces["ten_tinh_moi"].unique()}
        for new in provinces["ten_tinh_moi"].unique():
            self.lookup[self.key(new)] = new

    def key(self, value) -> str:
        k = norm_key(value)
        changed = True
        while changed:
            changed = False
            for p in self.PREFIXES:
                if k.startswith(p):
                    k, changed = k[len(p):], True
            for s in self.SUFFIXES:
                if k.endswith(s):
                    k, changed = k[: -len(s)], True
        return self.ALIASES.get(k, k)

    def resolve(self, series: pd.Series) -> tuple[pd.Series, dict]:
        raw = as_text(series)
        uniques = raw.dropna().unique()
        mapping = {u: self.lookup.get(self.key(u)) for u in uniques}
        resolved = raw.map(lambda v: mapping.get(v) if isinstance(v, str) else None)
        old_admin = raw.map(lambda v: isinstance(v, str) and mapping.get(v) is not None
                            and self.key(v) not in self.new_keys)
        stats = {
            "variants": set(uniques),
            "renamed": int((resolved.notna() & (resolved != raw)).sum()),
            "old_admin": int(old_admin.sum()),
            "missing": int(raw.isna().sum()),
            "unknown": int((raw.notna() & resolved.isna()).sum()),
            "old_flags": old_admin.astype(bool),
        }
        return resolved.fillna(UNKNOWN), stats


class SkuResolver:
    """Chuẩn hóa SKU về mã gốc trong danh mục; thiếu SKU thì tra ngược theo tên sản phẩm."""

    def __init__(self, products: pd.DataFrame):
        self.valid = set(products["sku"])
        self.by_name = {norm_key(n): s for s, n in zip(products["sku"], products["product_name"])}

    def resolve(self, sku: pd.Series, name: pd.Series) -> tuple[pd.Series, dict]:
        raw = as_text(sku)
        upper = raw.map(lambda v: v.upper() if isinstance(v, str) else None)
        base = upper.map(lambda v: (m.group(1) if (m := re.match(r"^([A-Z]{2}\d{2})", v)) else None)
                         if isinstance(v, str) else None)
        from_name = as_text(name).map(lambda v: self.by_name.get(norm_key(v)) if isinstance(v, str) else None)
        missing = base.isna()
        result = base.where(~missing, from_name)
        result = result.where(result.isin(self.valid))
        reformatted = (base.notna() & (base != raw)).astype(bool)
        recovered = (missing & result.notna()).astype(bool)
        stats = {
            "reformatted": int(reformatted.sum()),
            "recovered": int(recovered.sum()),
            "unknown": int(result.isna().sum()),
            "reformatted_flags": reformatted,
            "recovered_flags": recovered,
        }
        return result, stats


# ----------------------------------------------------------------------------- đọc file
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1258", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _find_header(rows: list[list]) -> int | None:
    best, best_hits = None, 1
    for i, row in enumerate(rows[:15]):
        cells = {str(v).strip() for v in row if v is not None and not (isinstance(v, float) and np.isnan(v))}
        hits = len(cells & _KNOWN_COLUMNS)
        if hits > best_hits:
            best, best_hits = i, hits
    return best


def read_tables(name: str, data: bytes) -> list[dict]:
    """Trả về các bảng đọc được trong file: [{sheet, header_row, frame}]"""
    suffix = Path(name).suffix.lower()
    tables = []
    if suffix == ".csv":
        text = _decode(data)
        try:
            sep = csv.Sniffer().sniff(text[:20000], delimiters=",;\t").delimiter
        except csv.Error:
            sep = ","
        head_rows = []
        for i, row in enumerate(csv.reader(io.StringIO(text), delimiter=sep)):
            head_rows.append(row)
            if i >= 15:
                break
        header = _find_header(head_rows)
        if header is not None:
            frame = pd.read_csv(io.StringIO(text), sep=sep, skiprows=header, dtype=str,
                                keep_default_na=False, na_values=[""])
            frame.columns = [str(c).strip() for c in frame.columns]
            tables.append({"sheet": "", "header_row": header + 1, "frame": frame.dropna(how="all")})
    elif suffix == ".xlsx":
        sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, header=None, dtype=object)
        for sheet, raw in sheets.items():
            header = _find_header(raw.head(15).values.tolist())
            if header is None:
                continue
            cols = [str(c).strip() if pd.notna(c) else f"_col{j}" for j, c in enumerate(raw.iloc[header])]
            frame = raw.iloc[header + 1:].copy()
            frame.columns = cols
            tables.append({"sheet": sheet, "header_row": header + 1,
                           "frame": frame.dropna(how="all").reset_index(drop=True)})
    return tables


def classify(columns) -> tuple[str, str] | None:
    cols = set(columns)
    for channel, spec in ORDER_SOURCES.items():
        if spec["signature"] <= cols:
            return "orders", channel
    for platform, spec in ADS_SOURCES.items():
        if spec["signature"] <= cols:
            return "ads", platform
    return None


def _pick(frame: pd.DataFrame, candidates: list[str]) -> tuple[pd.Series, str | None]:
    for c in candidates:
        if c in frame.columns:
            return frame[c], c
    return pd.Series([None] * len(frame), index=frame.index, dtype=object), None


# ----------------------------------------------------------------------------- làm sạch từng bảng
@dataclass
class Context:
    skus: SkuResolver
    provinces: ProvinceResolver
    issues: list = field(default_factory=list)
    samples: dict = field(default_factory=dict)
    province_variants: dict = field(default_factory=dict)

    def log(self, channel: str, issue: str, count: int, action: str) -> None:
        if count:
            self.issues.append({"Nguồn": channel, "Vấn đề phát hiện": issue, "Số dòng/ô": int(count),
                                "Cách xử lý": action})


def clean_orders(frame: pd.DataFrame, channel: str, source_file: str, ctx: Context) -> pd.DataFrame:
    spec = ORDER_SOURCES[channel]
    fields = spec["fields"]

    def get(name: str) -> pd.Series:
        return _pick(frame, fields.get(name, []))[0]

    _, date_col = _pick(frame, fields["order_datetime"])
    if date_col and date_col != fields["order_datetime"][0]:
        ctx.log(channel, f"Tên cột ngày giờ đổi theo phiên bản export ('{date_col}')", len(frame),
                "Ánh xạ nhiều tên cột về cùng một trường chuẩn")

    dt = parse_datetime(get("order_datetime"), spec["date_formats"])
    if spec.get("log_date", True):
        ctx.log(channel, f"Ngày giờ định dạng {spec['date_note']}", int(dt.notna().sum()),
                "Đọc theo đúng định dạng của nguồn, quy về giờ Việt Nam")

    sku, sku_stats = ctx.skus.resolve(get("sku"), get("product_name"))
    ctx.log(channel, "SKU sai định dạng (chữ thường, khoảng trắng, hậu tố biến thể)", sku_stats["reformatted"],
            "Chuẩn hóa về mã gốc trong danh mục sản phẩm")
    ctx.log(channel, "Thiếu SKU", sku_stats["recovered"], "Tra ngược mã SKU theo tên sản phẩm")

    if "quantity" in fields:
        qty = pd.to_numeric(get("quantity"), errors="coerce")
    else:
        qty = pd.Series(1.0, index=frame.index)
    if "line_amount" in fields:
        amount, n_text = parse_money(get("line_amount"))
    else:
        unit, n_text = parse_money(get("unit_price"))
        amount = unit * qty
    ctx.log(channel, "Số tiền lưu dạng chuỗi có dấu phân cách (vd. '459.000', '918,000')", n_text,
            "Bỏ ký hiệu & dấu phân cách, chuyển về số (VND)")

    status_raw = as_text(get("status"))
    status = status_raw.map(lambda v: spec["status_map"].get(v.lower()) if isinstance(v, str) else None)
    ctx.log(channel, "Trạng thái không có trong bảng ánh xạ", int(status.isna().sum()), "Gán 'Đang xử lý', cần rà soát")
    status = status.fillna("Đang xử lý")

    if _pick(frame, fields.get("customer", []))[1]:
        customer, cs = hash_customers(get("customer"), channel)
        ctx.log(channel, "Mã người mua (username/email) là dữ liệu cá nhân", cs["hashed"],
                "Mã hóa một chiều (SHA-256 + salt), không lưu bản gốc")
        ctx.log(channel, "Mã người mua viết hoa/thường, thừa khoảng trắng không thống nhất", cs["normalized"],
                "Chuẩn hóa trước khi mã hóa để nhận ra cùng một khách")
        ctx.log(channel, "Đơn không có mã người mua (đặt qua hotline, khách vãng lai)", cs["missing"],
                "Vẫn tính doanh thu; bỏ qua trong phân tích khách hàng")
    else:
        customer = pd.Series([None] * len(frame), index=frame.index, dtype=object)
        ctx.log(channel, "File không có cột mã người mua (bản export cũ)", len(frame),
                "Vẫn tính doanh thu; bỏ qua trong phân tích khách hàng")

    province, p = ctx.provinces.resolve(get("province"))
    ctx.province_variants.setdefault(channel, set()).update(p["variants"])
    ctx.log(channel, "Tên tỉnh/thành viết không thống nhất", p["renamed"],
            "Chuẩn hóa tên theo danh mục tỉnh/thành")
    ctx.log(channel, "Địa chỉ theo tỉnh cũ (trước sắp xếp 2025)", p["old_admin"], "Quy về 34 tỉnh/thành mới")
    ctx.log(channel, "Thiếu hoặc không nhận ra tỉnh/thành", p["missing"] + p["unknown"], f"Gán '{UNKNOWN}'")

    out = pd.DataFrame({
        "channel": channel,
        "order_id": as_text(get("order_id")),
        "line_key": as_text(get("line_id")) if "line_id" in fields else sku,
        "order_datetime": dt,
        "customer_id": customer,
        "sku": sku,
        "quantity": qty,
        "amount": amount,
        "status": status,
        "province": province,
        "is_test": (as_text(get("tags")).map(lambda v: isinstance(v, str) and "test" in v.lower())
                    if "tags" in fields else False),
        "source_file": source_file,
    })

    # ví dụ trước/sau cho tab Chất lượng dữ liệu
    if channel not in ctx.samples:
        raw_prov = as_text(get("province")).fillna("")
        score = ((province != raw_prov).astype(int) + 2 * p["old_flags"].astype(int)
                 + sku_stats["reformatted_flags"].astype(int) + 3 * sku_stats["recovered_flags"].astype(int))
        if channel == "TikTok Shop":   # ngày dễ bị đọc nhầm: cả hai số đầu đều <= 12
            d = as_text(get("order_datetime")).fillna("")
            ambiguous = d.str.match(r"^(0[1-9]|1[0-2])/(0[1-9]|1[0-2])/") & (d.str[:2] != d.str[3:5])
            score = score + 2 * ambiguous.astype(int)
        score = score.where(dt.notna(), -1)
        idx = list(score.sort_values(ascending=False, kind="stable").index[:5])
        if idx:
            show = [c for c in [_pick(frame, fields[f])[1] for f in ("order_id", "order_datetime", "sku",
                    "line_amount" if "line_amount" in fields else "unit_price", "status", "province")] if c]
            ctx.samples[channel] = (frame.loc[idx, show].reset_index(drop=True),
                                    out.loc[idx, ["order_id", "order_datetime", "sku", "amount", "status",
                                                  "province"]].reset_index(drop=True))
    return out


def clean_ads(frame: pd.DataFrame, platform: str, source_file: str, ctx: Context) -> pd.DataFrame:
    spec = ADS_SOURCES[platform]

    def get(name: str) -> pd.Series:
        return _pick(frame, spec["fields"][name])[0]

    campaign = as_text(get("campaign"))
    first = as_text(get("date"))
    total_rows = first.map(lambda v: isinstance(v, str) and v.lower().startswith("total")).astype(bool)
    ctx.log(platform, "Dòng tổng cộng lẫn trong bảng dữ liệu", int(total_rows.sum()), "Loại bỏ để không cộng trùng")

    spend, n1 = parse_money(get("spend"))
    ctx.log(platform, "Chi phí lưu dạng chuỗi có dấu phẩy", n1, "Chuyển về số (VND)")
    out = pd.DataFrame({
        "platform": platform,
        "date": parse_datetime(get("date"), spec["date_formats"]),
        "campaign": campaign,
        "spend": spend,
        "impressions": parse_money(get("impressions"))[0],
        "clicks": parse_money(get("clicks"))[0],
        "conv_value": parse_money(get("conv_value"))[0],
        "source_file": source_file,
    })
    return out[~total_rows & out["date"].notna()]


# ----------------------------------------------------------------------------- hợp nhất
@dataclass
class DatasetResult:
    orders: pd.DataFrame
    ads: pd.DataFrame
    files: pd.DataFrame
    issues: pd.DataFrame
    samples: dict
    summary: dict


def load_master() -> tuple[pd.DataFrame, pd.DataFrame]:
    return (pd.read_csv(MASTER_DIR / "products.csv"),
            pd.read_csv(MASTER_DIR / "provinces.csv"))


def load_campaigns() -> dict:
    """Chiến dịch quảng cáo -> kênh bán mà chiến dịch dẫn khách về (hoặc 'Nhiều kênh')."""
    path = MASTER_DIR / "campaigns.csv"
    if not path.exists():
        return {}
    m = pd.read_csv(path, dtype=str).dropna()
    valid = set(CHANNEL_ORDER) | {MULTI_CHANNEL}
    return {c.strip(): (k.strip() if k.strip() in valid else MULTI_CHANNEL) for c, k in zip(m["chien_dich"], m["kenh_dich"])}


def load_fees() -> pd.DataFrame:
    """Biểu phí sàn / thanh toán theo kênh: % trên doanh thu thuần (data/master/channel_fees.csv)."""
    path = MASTER_DIR / "channel_fees.csv"
    cols = ["kenh", "loai_phi", "ty_le", "ghi_chu"]
    if not path.exists():
        return pd.DataFrame(columns=cols)
    f = pd.read_csv(path, dtype={"kenh": str, "loai_phi": str, "ghi_chu": str})
    f["ty_le"] = pd.to_numeric(f["ty_le"], errors="coerce").fillna(0.0)
    return f.reindex(columns=cols)


def fee_rates() -> dict:
    """Tổng % phí trên doanh thu của từng kênh; kênh chưa khai báo = 0."""
    f = load_fees()
    rates = f.groupby("kenh")["ty_le"].sum().to_dict()
    return {ch: float(rates.get(ch, 0.0)) for ch in CHANNEL_ORDER}


def list_input_files(folder: Path = RAW_DIR) -> list[Path]:
    return sorted(p for p in folder.glob("*") if p.suffix.lower() in SUPPORTED_SUFFIXES and not p.name.startswith("~$"))


def build_dataset(files: list[tuple[str, bytes]]) -> DatasetResult:
    """files: danh sách (tên file, nội dung bytes) theo thứ tự đọc (file tải lên sau cùng)."""
    products, provinces = load_master()
    ctx = Context(SkuResolver(products), ProvinceResolver(provinces))
    order_parts, ad_parts, file_log = [], [], []

    for file_no, (name, data) in enumerate(files):
        try:
            tables = read_tables(name, data)
        except Exception as exc:  # file hỏng / sai định dạng
            file_log.append({"File": name, "Sheet": "", "Nhận diện": "Lỗi đọc file", "Dòng tiêu đề": None,
                             "Số dòng thô": 0, "Ghi chú": str(exc)[:120]})
            continue
        if not tables:
            file_log.append({"File": name, "Sheet": "", "Nhận diện": "Không nhận diện được", "Dòng tiêu đề": None,
                             "Số dòng thô": 0, "Ghi chú": "Không tìm thấy cột quen thuộc — bỏ qua"})
        for t in tables:
            kind = classify(t["frame"].columns)
            note = "" if t["header_row"] == 1 else f"Bỏ {t['header_row'] - 1} dòng thừa phía trên tiêu đề"
            entry = {"File": name, "Sheet": t["sheet"], "Dòng tiêu đề": t["header_row"],
                     "Số dòng thô": len(t["frame"]), "Ghi chú": note}
            if kind is None:
                file_log.append({**entry, "Nhận diện": "Không nhận diện được"})
                continue
            group, source = kind
            file_log.append({**entry, "Nhận diện": source})
            if group == "orders":
                part = clean_orders(t["frame"], source, name, ctx)
                part["file_no"] = file_no
                part["export_rank"] = part["order_datetime"].max()
                order_parts.append(part)
            else:
                part = clean_ads(t["frame"], source, name, ctx)
                part["file_no"] = file_no
                ad_parts.append(part)

    orders = _consolidate_orders(order_parts, products, ctx)
    ads = _consolidate_ads(ad_parts, ctx)
    files_df = pd.DataFrame(file_log, columns=["File", "Sheet", "Nhận diện", "Dòng tiêu đề", "Số dòng thô", "Ghi chú"])
    issues = pd.DataFrame(ctx.issues, columns=["Nguồn", "Vấn đề phát hiện", "Số dòng/ô", "Cách xử lý"])
    if len(issues):
        issues = (issues.groupby(["Nguồn", "Vấn đề phát hiện", "Cách xử lý"], sort=False, as_index=False)["Số dòng/ô"]
                  .sum()[["Nguồn", "Vấn đề phát hiện", "Số dòng/ô", "Cách xử lý"]])
        is_prov = issues["Vấn đề phát hiện"] == "Tên tỉnh/thành viết không thống nhất"
        issues.loc[is_prov, "Vấn đề phát hiện"] = issues.loc[is_prov, "Nguồn"].map(
            lambda ch: f"Tên tỉnh/thành viết không thống nhất ({len(ctx.province_variants.get(ch, ()))} cách viết)")
        order = {name: i for i, name in enumerate(CHANNEL_ORDER + PLATFORM_ORDER)}
        issues = issues.sort_values("Nguồn", key=lambda s: s.map(order), kind="stable").reset_index(drop=True)
    summary = {
        "n_files": len({f["File"] for f in file_log}),
        "n_raw_rows": int(files_df["Số dòng thô"].sum()) if len(files_df) else 0,
        "n_lines": len(orders),
        "n_orders": int(orders[["channel", "order_id"]].drop_duplicates().shape[0]) if len(orders) else 0,
        "n_ad_rows": len(ads),
        "date_min": orders["order_date"].min() if len(orders) else None,
        "date_max": orders["order_date"].max() if len(orders) else None,
        **ctx.samples.pop("_summary", {}),
    }
    return DatasetResult(orders, ads, files_df, issues, ctx.samples, summary)


def _consolidate_orders(parts: list[pd.DataFrame], products: pd.DataFrame, ctx: Context) -> pd.DataFrame:
    cols = ["channel", "order_id", "customer_id", "order_datetime", "order_date", "sku", "product_name", "category",
            "list_price", "cost_price", "quantity", "amount", "status", "province", "region", "source_file"]
    if not parts:
        return pd.DataFrame(columns=cols)
    df = pd.concat(parts, ignore_index=True)

    # 1) Trùng lặp: giữ bản ghi từ file có dữ liệu mới nhất (file export sau cập nhật trạng thái đơn)
    df = df.sort_values(["export_rank", "file_no"], kind="stable")
    key = ["channel", "order_id", "line_key"]
    has_key = df["order_id"].notna() & df["line_key"].notna()
    dup_all = df.duplicated(subset=key, keep=False) & has_key
    changed = df[dup_all].groupby(key)["status"].nunique()
    status_updates = changed[changed > 1].reset_index()
    for ch, n in status_updates.groupby("channel").size().items():
        ctx.log(ch, "Đơn xuất hiện lại trong file mới với trạng thái khác", int(n),
                "Lấy trạng thái từ file mới nhất")
    dup = df.duplicated(subset=key, keep="last") & has_key
    for ch, n in df[dup].groupby("channel").size().items():
        ctx.log(ch, "Dòng trùng lặp (file chồng lấn ngày hoặc export lặp)", int(n), "Loại bỏ, giữ 1 bản ghi")
    df = df[~dup]

    # 2) Đơn test
    test = df["is_test"].astype(bool)
    for ch, n in df[test].groupby("channel").size().items():
        ctx.log(ch, "Đơn test nội bộ (tag 'test')", int(n), "Loại khỏi phân tích")
    df = df[~test]

    # 3) Dòng không dùng được
    bad = df["order_datetime"].isna() | df["sku"].isna() | df["amount"].isna() | (df["amount"] < 0)
    for ch, n in df[bad].groupby("channel").size().items():
        ctx.log(ch, "Dòng thiếu ngày / SKU không có trong danh mục / số tiền lỗi", int(n), "Loại khỏi phân tích, lưu log")
    df = df[~bad]

    # 4) Gom về 1 dòng / đơn / SKU (Lazada xuất mỗi đơn vị sản phẩm 1 dòng)
    before = df.groupby("channel").size()
    df = (df.groupby(["channel", "order_id", "sku"], as_index=False, sort=False)
          .agg(order_datetime=("order_datetime", "first"), customer_id=("customer_id", "first"),
               quantity=("quantity", "sum"),
               amount=("amount", "sum"), status=("status", "last"), province=("province", "first"),
               source_file=("source_file", "last")))
    after = df.groupby("channel").size()
    for ch in before.index:
        merged = int(before[ch] - after.get(ch, 0))
        if ORDER_SOURCES[ch].get("row_per_unit"):
            ctx.log(ch, "Mỗi đơn vị sản phẩm là 1 dòng", merged, "Gộp về 1 dòng / đơn / SKU, cộng số lượng")

    # 5) Làm giàu từ danh mục
    if "cost_price" not in products.columns:          # danh mục cũ chưa có giá vốn
        products = products.assign(cost_price=np.nan)
    df = df.merge(products[["sku", "product_name", "category", "list_price", "cost_price"]], on="sku", how="left")
    df["region"] = df["province"].map(ctx.provinces.region).fillna(UNKNOWN)
    df["order_date"] = df["order_datetime"].dt.normalize()
    df["quantity"] = df["quantity"].fillna(1).astype(int)
    df["amount"] = df["amount"].round(0)
    df["channel"] = pd.Categorical(df["channel"], categories=CHANNEL_ORDER)
    df = df.sort_values(["order_datetime", "channel"]).reset_index(drop=True)
    return df[cols]


def _consolidate_ads(parts: list[pd.DataFrame], ctx: Context) -> pd.DataFrame:
    cols = ["platform", "date", "campaign", "target_channel", "spend", "impressions", "clicks", "conv_value",
            "source_file"]
    if not parts:
        return pd.DataFrame(columns=cols)
    df = pd.concat(parts, ignore_index=True).sort_values("file_no", kind="stable")
    dup = df.duplicated(subset=["platform", "campaign", "date"], keep="last")
    for pf, n in df[dup].groupby("platform").size().items():
        ctx.log(pf, "Dòng quảng cáo trùng ngày/chiến dịch", int(n), "Giữ bản ghi từ file mới nhất")
    df = df[~dup].copy()
    for c in ("spend", "impressions", "clicks", "conv_value"):
        df[c] = df[c].fillna(0)
    target = df["campaign"].map(load_campaigns())
    for pf, n in df[target.isna()].groupby("platform").size().items():
        ctx.log(pf, "Chiến dịch chưa khai báo kênh đích (data/master/campaigns.csv)", int(n),
                f"Gán '{MULTI_CHANNEL}': phân bổ theo tỷ trọng doanh thu các kênh")
    df["target_channel"] = target.fillna(MULTI_CHANNEL)
    df["platform"] = pd.Categorical(df["platform"], categories=PLATFORM_ORDER)
    return df.sort_values(["date", "platform"]).reset_index(drop=True)[cols]


# ----------------------------------------------------------------------------- xuất dữ liệu sạch
EXPORT_COLUMNS = {
    "channel": "Kênh", "order_id": "Mã đơn", "customer_id": "Mã khách (đã mã hóa)", "order_datetime": "Thời gian đặt",
    "sku": "SKU",
    "product_name": "Sản phẩm", "category": "Danh mục", "quantity": "Số lượng", "amount": "Thành tiền (VND)",
    "status": "Trạng thái", "province": "Tỉnh/Thành (34 đơn vị)", "region": "Vùng", "source_file": "File nguồn",
}
EXPORT_ADS_COLUMNS = {
    "platform": "Nền tảng", "date": "Ngày", "campaign": "Chiến dịch", "target_channel": "Kênh đích",
    "spend": "Chi phí (VND)",
    "impressions": "Lượt hiển thị", "clicks": "Lượt click", "conv_value": "Giá trị chuyển đổi (nền tảng báo cáo)",
    "source_file": "File nguồn",
}


def orders_for_export(orders: pd.DataFrame) -> pd.DataFrame:
    return orders[list(EXPORT_COLUMNS)].rename(columns=EXPORT_COLUMNS)


def to_excel_bytes(result: DatasetResult) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        orders_for_export(result.orders).to_excel(xw, sheet_name="Don_hang", index=False)
        result.ads[list(EXPORT_ADS_COLUMNS)].rename(columns=EXPORT_ADS_COLUMNS).to_excel(
            xw, sheet_name="Quang_cao", index=False)
        result.issues.to_excel(xw, sheet_name="Nhat_ky_lam_sach", index=False)
        result.files.to_excel(xw, sheet_name="Danh_sach_file", index=False)
    return buf.getvalue()


def to_csv_bytes(orders: pd.DataFrame) -> bytes:
    return orders_for_export(orders).to_csv(index=False).encode("utf-8-sig")


if __name__ == "__main__":
    import time

    t0 = time.time()
    res = build_dataset([(p.name, p.read_bytes()) for p in list_input_files()])
    print(f"Xong trong {time.time() - t0:.1f}s")
    print(res.summary)
    print(res.files.to_string())
    print(res.issues.to_string())
