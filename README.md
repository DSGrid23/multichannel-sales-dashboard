# Dashboard Bán hàng & Marketing Đa kênh

Dự án này gom file export **thô** từ Shopee, TikTok Shop, Lazada, Website và 3 nền tảng quảng cáo (Facebook, Google, TikTok), làm sạch và hợp nhất chúng. Kết quả là một dashboard **nhiều trang** về doanh thu, khách hàng, lợi nhuận và quảng cáo. Các biểu đồ **lọc chéo** được với nhau: bấm vào một kênh, sản phẩm hay tỉnh trên biểu đồ là cả trang lọc theo phần tử đó. Dashboard có **bản đồ 34 tỉnh/thành** và **cập nhật lại được mỗi khi có file mới**. Giao diện lấy cảm hứng từ AdminLTE.

> Đây là dự án demo. Toàn bộ dữ liệu trong repo là dữ liệu mô phỏng, được cố ý làm "bẩn" để giống file export thực tế. Khác biệt giữa các kênh (giờ mua, số sản phẩm mỗi đơn, mức giảm giá, vùng mạnh, tỷ lệ khách quay lại) là giả định mô phỏng trong `scripts/generate_sample_data.py`, không phải số liệu thị trường. Giá vốn và biểu phí sàn cũng là số giả định. Username và email người mua trong file mẫu là tên giả, email thuộc các tên miền dành riêng cho ví dụ (`example.com/.net/.org`).

**Demo trực tuyến:** https://multichannel-sales-dashboard.streamlit.app

![Tổng quan](docs/screenshots/01_tong_quan.png)

## Các trang

| Trang | Nội dung |
|---|---|
| Tổng quan | KPI (doanh thu, đơn, AOV, hủy/hoàn, chi phí QC, MER), xu hướng và cơ cấu theo kênh, nhận định tự động, lịch doanh thu theo ngày (bấm một ngày để xem chi tiết), thác nước từ giá niêm yết đến doanh thu thuần, tăng trưởng so với tháng trước, top sản phẩm/tỉnh |
| Kênh bán | Bảng hiệu quả từng kênh, tỷ trọng theo thời gian, phân bố giá trị đơn (box plot), giờ mua sắm của từng kênh, số sản phẩm mỗi đơn, khung giờ đặt hàng, hủy & hoàn |
| Sản phẩm | Doanh thu theo danh mục, cơ cấu danh mục trong từng kênh, phân nhóm ABC (đường Pareto), giá bán và số lượng (biểu đồ bóng), top 10, sản phẩm thường mua cùng nhau, bảng chi tiết |
| Khu vực | **Bản đồ 34 tỉnh/thành: bấm vào tỉnh để lọc**, thẻ chi tiết tỉnh, top tỉnh, cơ cấu kênh theo vùng, bảng 34 tỉnh |
| Khách hàng | Doanh thu từ khách mới và khách quay lại, tỷ lệ khách mới mua lại trong 90 ngày theo kênh, giữ chân theo tháng mua đầu (cohort), chu kỳ mua lại, doanh thu tích lũy mỗi khách theo kênh, nhóm khách RFM kèm gợi ý hành động |
| Lợi nhuận | Lợi nhuận gộp, quảng cáo phân bổ, lãi sau quảng cáo, POAS; thác nước từ doanh thu thuần đến lãi; cấu trúc lãi/lỗ từng kênh; biên lãi theo tháng; kinh tế trên mỗi đơn; biên lãi theo sản phẩm và danh mục; bảng lãi lỗ |
| Quảng cáo | Chi phí, CTR, CPC, ROAS theo nền tảng/chiến dịch, chi phí và ROAS từng chiến dịch (biểu đồ bóng), cơ cấu chi phí theo nền tảng, đối chiếu với MER (doanh thu thực ÷ chi phí) |
| Chất lượng dữ liệu | Luồng xử lý, nhật ký từng lỗi đã sửa, ví dụ trước/sau, danh sách file đã đọc |
| Cập nhật dữ liệu | Tải file mới, xem dữ liệu đã thay đổi gì, tải bộ dữ liệu sạch (Excel/CSV) |
| Hướng dẫn | Cách đọc dashboard, định nghĩa chỉ số, quy trình cập nhật |

**Các dạng biểu đồ:** đường xu hướng, cột chồng 100%, thanh ngang có đường tham chiếu, thác nước, lịch nhiệt theo ngày, cột tăng/giảm, heatmap, ma trận cohort, histogram, hộp phân bố (box plot), đường Pareto/ABC, đường tích lũy, thanh lãi/lỗ có phần âm, biểu đồ bóng và bản đồ tỉnh/thành. Phần lớn biểu đồ có nhãn số hoặc mục *Bảng số liệu* đi kèm; bảng màu đã được kiểm tra cho người mù màu.

**Bộ lọc** nằm ở đầu mỗi trang phân tích: thời gian, kênh, danh mục, vùng, sản phẩm, tỉnh/thành. Trang Quảng cáo có thêm lọc theo nền tảng và chiến dịch. Bộ lọc **được giữ nguyên khi chuyển trang**. Khi chọn một khoảng ngắn hơn toàn bộ dữ liệu, các chỉ số hiện thêm mức thay đổi so với kỳ trước.

**Lọc chéo giữa biểu đồ:** 24 biểu đồ trên 7 trang phân tích có nhãn *Bấm để lọc*. Bấm vào một thanh, điểm, ô heatmap hay tỉnh trên bản đồ là cả trang lọc theo phần tử đó; bấm lại để bỏ. Lựa chọn được ghi vào chính thanh bộ lọc, nên vẫn giữ khi chuyển trang và bỏ được bằng *Đặt lại*. Biểu đồ được bấm vẫn hiện đủ phần tử để so sánh: phần đang chọn đậm, phần còn lại mờ đi. Ô heatmap *danh mục × kênh* lọc cùng lúc hai chiều. Lịch doanh thu theo ngày và nhóm khách RFM thì mở thẻ chi tiết ngay trong trang.

![Lọc chéo: bấm TikTok Shop trên biểu đồ lãi/lỗ](docs/screenshots/09_loc_cheo.png)

![Bản đồ khu vực](docs/screenshots/02_khu_vuc_ban_do.png)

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
| Dữ liệu cá nhân người mua | Cột `Người Mua`, `Buyer Username`, email khách; cùng một người nhưng viết hoa/thường, thừa khoảng trắng khác nhau |
| Thiếu dữ liệu để tính lãi | File đơn hàng chỉ có giá bán; báo cáo quảng cáo không ghi chiến dịch chạy cho kênh nào |

## Giải pháp cho từng yêu cầu

| Yêu cầu | Cách đáp ứng |
|---|---|
| Làm sạch và hợp nhất dữ liệu | `src/pipeline.py` tự tìm dòng tiêu đề và nhận diện kênh theo tập cột. Sau đó chuẩn hóa về một schema chung, khử trùng và ghi nhật ký từng lỗi |
| Dashboard trực quan | 10 trang với KPI, biểu đồ, bản đồ và bảng chi tiết. Bộ lọc dùng chung giữa các trang, bấm vào biểu đồ để lọc chéo, nhận định tự tính lại theo bộ lọc |
| Phân tích khách hàng mà không giữ dữ liệu cá nhân | Username/email được chuẩn hóa rồi mã hóa một chiều (SHA-256 + salt) ngay khi đọc file. Dữ liệu sạch và file tải về chỉ chứa mã khách (vd. `SP-3f9a2c1b7d0e`), đủ để đếm khách quay lại, cohort, RFM |
| Biết kênh nào thực sự có lời | Giá vốn (`products.csv`), biểu phí từng kênh (`channel_fees.csv`) và kênh đích của từng chiến dịch (`campaigns.csv`) là các file danh mục sửa được bằng Excel. Chiến dịch chạy cho nhiều kênh được chia theo tỷ trọng doanh thu |
| Refresh khi có file mới | Thả file vào `data/raw/` rồi bấm *Làm mới dữ liệu*, hoặc tải file lên ngay trên app. File chồng lấn ngày không gây trùng, trạng thái đơn lấy theo file mới nhất |
| Bàn giao source và hướng dẫn | Mã nguồn có kiểm thử (`pytest`), [hướng dẫn sử dụng](docs/HUONG_DAN_SU_DUNG.md) và trang Hướng dẫn ngay trong app |
| Client kiểm soát dữ liệu | Chạy trên máy hoặc tài khoản của client, không cần data platform riêng. Dữ liệu chỉ là các file trong một thư mục |

## Ảnh chụp

| Kênh bán | Sản phẩm |
|---|---|
| ![Kênh bán](docs/screenshots/03_kenh_ban.png) | ![Sản phẩm](docs/screenshots/04_san_pham.png) |

| Khách hàng | Lợi nhuận |
|---|---|
| ![Khách hàng](docs/screenshots/07_khach_hang.png) | ![Lợi nhuận](docs/screenshots/08_loi_nhuan.png) |

| Quảng cáo | Chất lượng dữ liệu |
|---|---|
| ![Quảng cáo](docs/screenshots/05_quang_cao.png) | ![Chất lượng dữ liệu](docs/screenshots/06_chat_luong_du_lieu.png) |

## Cập nhật bằng file mới

Vào trang **Cập nhật dữ liệu**, tải lên file CSV/Excel cùng định dạng với file export (giống các file trong `data/raw/` và `sample_updates/`). Hoặc bấm **Thử với file mẫu 01–13/12/2026** để xem ngay.

- Kênh được nhận diện theo **tên cột**, không theo tên file. Đổi tên file, dòng tiêu đề lệch xuống vài dòng hay có thêm cột lạ vẫn đọc được.
- Mọi trang, bộ lọc và bản đồ cập nhật ngay. File chồng lấn ngày không gây trùng, trạng thái đơn lấy theo file mới nhất.
- File không khớp mẫu nào được báo tên và bỏ qua. Dòng có SKU chưa có trong `data/master/products.csv` bị loại và được báo số dòng.
- Giá vốn, biểu phí sàn và kênh đích của chiến dịch quảng cáo nằm trong `data/master/` (`products.csv`, `channel_fees.csv`, `campaigns.csv`). Chiến dịch chưa khai báo được tính là chạy cho nhiều kênh.
- Trên bản demo online, file tải lên chỉ có tác dụng trong phiên của người tải và mất khi tải lại trang. Muốn cập nhật cho mọi người, thêm file vào `data/raw/` của repo; Streamlit Cloud tự chạy lại với dữ liệu mới.

## Chạy trên máy

```bash
pip install -r requirements.txt
streamlit run app.py
```

Trên Windows có thể nháy đúp file `chay_dashboard.bat`.

## Cấu trúc thư mục

```
app.py                           điều hướng 10 trang, bộ lọc dùng chung, lọc chéo, nội dung từng trang
settings.py                      tên hiển thị, thông tin liên hệ
src/pipeline.py                  đọc file, nhận diện nguồn, làm sạch, hợp nhất, ghi nhật ký
src/metrics.py                   chỉ số, chuỗi thời gian, khách hàng, lãi lỗ, nhận định tự động
src/charts.py                    biểu đồ & bản đồ, mã hóa/đọc lại lựa chọn khi bấm biểu đồ
src/ui.py                        CSS và thành phần giao diện kiểu AdminLTE (small-box, info-box, card)
assets/                          logo
static/world_110m.json           nền bản đồ cho Plotly, phục vụ tại chỗ (không phụ thuộc CDN)
data/raw/                        file export thô (file mới đặt vào đây)
data/master/                     sản phẩm (giá niêm yết, giá vốn), biểu phí kênh, kênh đích chiến dịch,
                                 bảng quy đổi tỉnh 63 → 34, ranh giới 34 tỉnh/thành
sample_updates/                  file mẫu 01–13/12/2026 để thử tính năng cập nhật
scripts/generate_sample_data.py  sinh lại bộ dữ liệu mô phỏng
scripts/build_vn_geojson.py      tạo file ranh giới tỉnh rút gọn từ dữ liệu gốc
tests/                           kiểm thử pipeline, bộ lọc, bản đồ, khách hàng, lợi nhuận, lọc chéo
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
- Mọi tỉnh/thành đều quy về 34 đơn vị hành chính mới, và bản đồ có đúng 34 tỉnh/thành.
- Bộ lọc kết hợp nhiều tiêu chí cho kết quả đúng.
- Thác nước từ giá niêm yết khớp đúng doanh thu thuần, các tỷ trọng cộng đủ 100%, phân nhóm ABC đúng ngưỡng 80%.
- File mới cập nhật đúng trạng thái đơn hàng.
- Username/email gốc không xuất hiện ở bất kỳ cột nào của dữ liệu sạch; cùng một người viết hoa/thường khác nhau vẫn ra cùng một mã khách.
- Thứ tự đơn của từng khách đúng; cohort có tháng đầu 100% và để trống ô chưa đủ thời gian quan sát; nhóm RFM phủ đủ mọi khách.
- Lãi lỗ khép kín (doanh thu − giá vốn − phí = lợi nhuận gộp; lợi nhuận gộp − quảng cáo = lãi sau quảng cáo), quảng cáo được phân bổ hết kể cả khi lọc theo danh mục.
- Bấm biểu đồ đọc lại đúng phần tử (kể cả ô heatmap), bấm lại thì bỏ lọc.

## Deploy lên Streamlit Community Cloud

1. Đưa thư mục này lên một repo GitHub.
2. Vào [share.streamlit.io](https://share.streamlit.io) và đăng nhập bằng tài khoản GitHub.
3. Bấm **Create app** → *Yup, I have an app*, rồi chọn repo, branch `main` và file `app.py`.
4. Trong *Advanced settings*, chọn Python 3.13, sau đó bấm **Deploy**. Mỗi lần push lên `main`, app sẽ tự cập nhật.
5. Với dữ liệu thật, vào *Settings* → *Secrets* và thêm dòng `CUSTOMER_ID_SALT = "<chuỗi bí mật>"` (Streamlit đưa các khóa cấp gốc trong Secrets vào biến môi trường). Giữ chuỗi này cố định để mã khách không đổi giữa các lần chạy.

## Nguồn & ghi công

- **Ranh giới 34 tỉnh/thành từ 2025** (gồm quần đảo Hoàng Sa, Trường Sa): [nguyenduy1133/Free-GIS-Data](https://github.com/nguyenduy1133/Free-GIS-Data). Dữ liệu đã được rút gọn để hiển thị trên web; nhãn đơn vị mã 31 được sửa thành Đồng Tháp (xem `scripts/build_vn_geojson.py`).
- **Nền bản đồ Plotly:** `sane-topojson` (MIT).
- **Ý tưởng giao diện:** [AdminLTE](https://github.com/ColorlibHQ/AdminLTE) (MIT), dựng lại bằng CSS trong Streamlit.

## Công nghệ

Python · pandas · Plotly · Streamlit · openpyxl
