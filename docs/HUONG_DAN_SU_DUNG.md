# Hướng dẫn sử dụng — Dashboard Bán hàng & Marketing Đa kênh

Tài liệu dành cho người dùng hằng ngày (không cần biết lập trình). Phần 6 dành cho người bảo trì.

---

## 1. Cài đặt lần đầu

**Cần có:** máy Windows hoặc macOS cài Python 3.11 trở lên (tải tại python.org). Trên Windows, khi cài nhớ tick ô *Add Python to PATH*.

- **Windows:** nháy đúp `chay_dashboard.bat`. Lần đầu máy sẽ tự cài thư viện trong vài phút, sau đó trình duyệt mở dashboard tại `http://localhost:8501`.
- **macOS / Linux:** mở Terminal tại thư mục dự án rồi chạy:
  ```bash
  pip install -r requirements.txt
  streamlit run app.py
  ```

Muốn tắt dashboard thì đóng cửa sổ dòng lệnh. Lần sau chỉ cần chạy lại bước trên.

## 2. Cập nhật dữ liệu định kỳ (hằng tuần / hằng tháng)

1. Xuất báo cáo đơn hàng từ trang quản trị của từng kênh và báo cáo chi phí từ các nền tảng quảng cáo như thường lệ. **Không cần mở hay sửa file.**
2. Chép các file vào thư mục `data/raw/`, giữ nguyên tên và định dạng gốc (CSV hoặc Excel).
3. Trên dashboard, bấm **Làm mới dữ liệu** ở thanh bên trái.
4. Mở tab **Chất lượng dữ liệu** để xem có cảnh báo mới không (xem mục 5).

**Lưu ý**
- Không cần xóa file cũ. File mới chồng lấn ngày với file cũ cũng không gây trùng, vì hệ thống giữ bản ghi từ file có dữ liệu mới nhất. Nhờ vậy, đơn "Đang giao" ở kỳ trước sẽ tự chuyển sang "Hoàn thành" hoặc "Hoàn trả".
- File tạm của Excel (tên bắt đầu bằng `~$`) được tự động bỏ qua.
- Ngoài cách trên, có thể tải file lên ở tab **Cập nhật dữ liệu**. Cách này chỉ có tác dụng trong phiên đang mở và phù hợp để xem nhanh. Muốn lưu lâu dài thì vẫn chép file vào `data/raw/`.

## 3. Đọc dashboard

Thanh bên trái có 2 nhóm trang:

| Nhóm | Trang | Dùng để |
|---|---|---|
| Phân tích | Tổng quan | Theo dõi nhanh doanh thu, đơn, giá trị đơn, hủy/hoàn, chi phí quảng cáo; xu hướng theo kênh; nhận định tự động |
| | Kênh bán | So sánh các kênh: quy mô, tỷ trọng theo thời gian, giá trị đơn, khung giờ đặt hàng, hủy & hoàn |
| | Sản phẩm | Danh mục, top sản phẩm, cơ cấu danh mục trong từng kênh, sản phẩm thường mua cùng nhau, bảng chi tiết |
| | Khu vực | Bản đồ 34 tỉnh/thành, top tỉnh, cơ cấu kênh theo vùng, bảng chi tiết |
| | Quảng cáo | Chi phí, CTR, CPC, ROAS theo nền tảng và chiến dịch, MER |
| Dữ liệu | Chất lượng dữ liệu | Xem lỗi đã phát hiện, cách xử lý, ví dụ trước/sau, danh sách file đã đọc |
| | Cập nhật dữ liệu | Tải file mới lên, xem dữ liệu đã thay đổi gì, tải bộ dữ liệu sạch (Excel/CSV) |
| | Hướng dẫn | Tóm tắt cách dùng ngay trong app |

**Bộ lọc** nằm ở đầu mỗi trang phân tích:
- Gồm khoảng thời gian, kênh bán, danh mục và vùng. Sản phẩm và tỉnh/thành nằm trong nút **Bộ lọc khác**.
- Ô để trống nghĩa là lấy tất cả.
- Bộ lọc **giữ nguyên khi chuyển trang**. Muốn bỏ hết, bấm **Đặt lại**.
- Dòng cuối thanh bộ lọc cho biết đang xem khoảng thời gian nào và những bộ lọc nào đang áp dụng.

**Bản đồ (trang Khu vực):**
- **Bấm vào một tỉnh** để lọc cả dashboard theo tỉnh đó. Thẻ *Chi tiết* sẽ hiện doanh thu, đơn hàng và cơ cấu kênh của tỉnh.
- Bấm lại vào tỉnh đó hoặc bấm **Bỏ chọn tỉnh** để bỏ lọc.
- Màu càng đậm thì doanh thu càng cao. Thang màu dạng log nên các tỉnh nhỏ vẫn phân biệt được với nhau.

**Mẹo**
- Rê chuột lên biểu đồ để xem số chi tiết. Bấm vào tên kênh ở chú thích để ẩn hoặc hiện đường của kênh đó.
- Dưới các biểu đồ xu hướng có mục **Bảng số liệu** để xem hoặc copy số.
- Chọn 30 ngày, 90 ngày, 6 tháng hoặc từ đầu năm thì các ô chỉ số hiện thêm mức thay đổi so với *kỳ trước* (khoảng liền trước, cùng số ngày).
- Biểu đồ xem theo tuần/tháng chỉ vẽ các kỳ **trọn vẹn**, để kỳ đang dở dang không bị hiểu nhầm là sụt giảm.

## 4. Định nghĩa chỉ số

| Chỉ số | Cách tính |
|---|---|
| Doanh thu thuần | Tiền hàng sau giảm giá của đơn *Hoàn thành* và *Đang xử lý* (không tính đơn hủy/hoàn) |
| Đơn thành công | Số đơn không bị hủy hoặc hoàn trả |
| Giá trị đơn trung bình (AOV) | Doanh thu thuần ÷ đơn thành công |
| Giảm giá TB | 1 − doanh thu ÷ (số lượng × giá niêm yết) |
| Sản phẩm bán ra | Tổng số lượng sản phẩm trong các đơn thành công |
| Tỷ lệ hủy + hoàn | (Đơn hủy + đơn hoàn trả) ÷ tổng đơn đặt |
| CTR | Lượt click ÷ lượt hiển thị |
| CPC | Chi phí quảng cáo ÷ lượt click |
| ROAS nền tảng | Giá trị chuyển đổi do nền tảng tự ghi nhận ÷ chi phí |
| MER | Doanh thu thuần thực tế của cả 4 kênh ÷ tổng chi phí quảng cáo |

ROAS do từng nền tảng báo cáo thường bị cộng trùng, vì một đơn có thể được nhiều nền tảng cùng ghi nhận. MER là con số đối chiếu với doanh thu thật.

**Trạng thái đơn được quy về 4 nhóm**

| Nhóm chuẩn | Shopee | Lazada | TikTok Shop | Website |
|---|---|---|---|---|
| Hoàn thành | Hoàn thành | delivered | Completed | paid |
| Đang xử lý | Đang giao | shipped | In transit | pending |
| Đã hủy | Đã hủy | canceled | Canceled | voided |
| Hoàn trả | Trả hàng/Hoàn tiền | returned | Returned | refunded |

## 5. Khi tab Chất lượng dữ liệu có cảnh báo

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| File ghi "Không nhận diện được" | File không phải báo cáo đơn hàng/quảng cáo, hoặc kênh vừa đổi tên cột | Kiểm tra lại file. Nếu kênh đổi định dạng, nhờ người bảo trì thêm tên cột mới (mục 6) |
| "SKU không có trong danh mục" | Có sản phẩm mới | Thêm một dòng vào `data/master/products.csv` rồi bấm Làm mới dữ liệu |
| Số đơn "Không xác định" tỉnh/thành tăng | Địa chỉ trống hoặc viết kiểu lạ | Thêm cách viết vào `data/master/provinces.csv` |
| "Trạng thái không có trong bảng ánh xạ" | Kênh có thêm trạng thái mới | Bổ sung vào `status_map` của kênh đó (mục 6) |

## 6. Dành cho người bảo trì

- **Thêm sản phẩm:** `data/master/products.csv` (sku, tên, danh mục, giá niêm yết).
- **Bảng tỉnh/thành:** `data/master/provinces.csv`, gồm tên cũ → tên mới (34 đơn vị) → vùng. Các cách viết tắt như `HCM`, `TP.HCM`, `Hanoi` nằm trong `ProvinceResolver.ALIASES` (`src/pipeline.py`).
- **Thêm kênh bán:** thêm một mục vào `ORDER_SOURCES` trong `src/pipeline.py`, gồm:
  - `signature`: các cột dùng để nhận diện file.
  - `fields`: cột nguồn tương ứng với từng trường chuẩn.
  - `date_formats`: định dạng ngày giờ của file.
  - `status_map`: bảng quy đổi trạng thái.

  Phần còn lại tự chạy.
- **Thêm nền tảng quảng cáo:** thêm một mục vào `ADS_SOURCES`.
- **Kiểm thử sau khi sửa:** `pip install pytest` rồi `pytest -q`.
- **Tên hiển thị, liên hệ:** `settings.py`.

## 7. Dữ liệu và quyền truy cập

- Toàn bộ dữ liệu là các file trong thư mục dự án. Khi chạy bằng `streamlit run app.py` trên máy nội bộ, dữ liệu không rời khỏi máy.
- Tài khoản các kênh, file nguồn và mã nguồn đều do doanh nghiệp quản lý. Dashboard không cần data platform hay tài khoản dịch vụ riêng.
- Nếu cần chia sẻ qua internet, hãy deploy từ một **repo riêng tư (private)**. Không đưa dữ liệu thật lên repo công khai.
