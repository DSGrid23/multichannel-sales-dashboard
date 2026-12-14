# Dashboard Bán hàng & Marketing Đa kênh

Dự án gom file export **thô** từ Shopee, TikTok Shop, Lazada, Website và 3 nền tảng quảng cáo (Facebook, Google, TikTok), làm sạch và hợp nhất chúng. Kết quả là một dashboard theo dõi doanh thu và hiệu quả quảng cáo, **cập nhật lại được mỗi khi có file mới**.

> Đây là dự án demo. Toàn bộ dữ liệu trong repo là dữ liệu mô phỏng, được cố ý làm "bẩn" để giống file export thực tế.

**Demo trực tuyến:** _(dán link Streamlit vào đây sau khi deploy)_

![Tổng quan bán hàng](docs/screenshots/01_tong_quan.png)

## Bài toán

Mỗi kênh xuất file theo một kiểu riêng nên không thể ghép thẳng với nhau:

| Vấn đề | Ví dụ trong dữ liệu mẫu |
|---|---|
| Dòng tiêu đề không nằm ở dòng 1 | File Excel Shopee có 3 dòng thừa phía trên; sheet Google Ads có 2 dòng tiêu đề báo cáo |
| Ngày giờ nhiều định dạng | `04/03/2026 14:22` (Shopee) · `03/04/2026 02:22:10 PM` (TikTok, kiểu Mỹ) · ISO có múi giờ (Website) |
| Số tiền lưu dạng chữ | `459.000` · `918,000` · `459000.00` |
| SKU không thống nhất | `sk03`, ` SK03 `, `SK03-V2`, có dòng thiếu SKU |
| Tên tỉnh cũ/mới, có dấu/không dấu lẫn lộn | `TP.HCM`, `Ho Chi Minh City`, `Bình Dương` (nay thuộc TP. Hồ Chí Minh) |
| Dữ liệu trùng lặp | Các file theo quý chồng lấn ngày nhau; file export bị lặp dòng |
| Cấu trúc khác nhau | Lazada ghi mỗi đơn vị sản phẩm thành 1 dòng; TikTok đổi tên cột giữa 2 lần export |
| Dữ liệu rác | Đơn test nội bộ; dòng "Total" trong báo cáo quảng cáo |

## Giải pháp cho từng yêu cầu

| Yêu cầu | Cách đáp ứng |
|---|---|
| Làm sạch và hợp nhất dữ liệu | `src/pipeline.py` tự tìm dòng tiêu đề và nhận diện kênh theo tập cột. Sau đó chuẩn hóa về một schema chung, khử trùng và ghi nhật ký từng lỗi |
| Dashboard trực quan | 2 tab phân tích (bán hàng, quảng cáo), bộ lọc thời gian/kênh/danh mục, so sánh với kỳ trước và nhận định tự động. Mỗi biểu đồ có bảng số liệu đi kèm |
| Refresh khi có file mới | Thả file vào `data/raw/` rồi bấm *Làm mới dữ liệu*, hoặc tải file lên ngay trên app. File chồng lấn ngày không gây trùng, trạng thái đơn lấy theo file mới nhất |
| Bàn giao source và hướng dẫn | Mã nguồn có kiểm thử (`pytest`), [hướng dẫn sử dụng](docs/HUONG_DAN_SU_DUNG.md) và tab Hướng dẫn ngay trong app |
| Client kiểm soát dữ liệu | Chạy trên máy hoặc tài khoản của client, không cần data platform riêng. Dữ liệu chỉ là các file trong một thư mục |

## Ảnh chụp

| Hiệu quả quảng cáo | Chất lượng dữ liệu |
|---|---|
| ![Hiệu quả quảng cáo](docs/screenshots/02_quang_cao.png) | ![Chất lượng dữ liệu](docs/screenshots/03_chat_luong_du_lieu.png) |

Thử cập nhật dữ liệu ngay trên app: vào tab **Cập nhật dữ liệu** → bấm **Thử với file mẫu 01–13/12/2026**.

![Cập nhật dữ liệu](docs/screenshots/04_cap_nhat_du_lieu.png)

## Chạy trên máy

```bash
pip install -r requirements.txt
streamlit run app.py
```

Trên Windows có thể nháy đúp file `chay_dashboard.bat`.

## Cấu trúc thư mục

```
app.py                           giao diện Streamlit
settings.py                      tên hiển thị, thông tin liên hệ
src/pipeline.py                  đọc file, nhận diện nguồn, làm sạch, hợp nhất, ghi nhật ký
src/metrics.py                   chỉ số, chuỗi thời gian, nhận định tự động, định dạng số kiểu Việt Nam
src/charts.py                    biểu đồ dùng chung (bảng màu đã kiểm tra cho người mù màu)
data/raw/                        file export thô (file mới đặt vào đây)
data/master/                     danh mục sản phẩm, bảng quy đổi tỉnh/thành 63 → 34
sample_updates/                  file mẫu 01–13/12/2026 để thử tính năng cập nhật
scripts/generate_sample_data.py  sinh lại bộ dữ liệu mô phỏng
tests/                           kiểm thử pipeline
docs/                            hướng dẫn sử dụng, ảnh chụp màn hình
```

## Kiểm thử

```bash
pip install pytest
pytest -q
```

Bộ kiểm thử kiểm tra các điểm sau:
- Tổng tiền sau làm sạch khớp với file gốc.
- Không còn dòng trùng.
- Ngày kiểu Mỹ không bị đảo ngày/tháng.
- Mọi tỉnh/thành đều quy về 34 đơn vị hành chính mới.
- File mới cập nhật đúng trạng thái đơn hàng.

## Deploy lên Streamlit Community Cloud

1. Đưa thư mục này lên một repo GitHub.
2. Vào [share.streamlit.io](https://share.streamlit.io) và đăng nhập bằng tài khoản GitHub.
3. Bấm **Create app** → *Yup, I have an app*, rồi chọn repo, branch `main` và file `app.py`.
4. Trong *Advanced settings*, chọn Python 3.12 hoặc 3.13, sau đó bấm **Deploy**.

## Công nghệ

Python · pandas · Plotly · Streamlit · openpyxl
