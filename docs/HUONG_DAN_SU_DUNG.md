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
- Ngoài cách trên, có thể tải file lên ở trang **Cập nhật dữ liệu**. Cách này chỉ có tác dụng trong phiên đang mở và phù hợp để xem nhanh. Muốn lưu lâu dài thì vẫn chép file vào `data/raw/`.

**Khi tải file lên ở trang Cập nhật dữ liệu**
- Hệ thống nhận diện kênh theo **tên cột**, không theo tên file. Đổi tên file thoải mái; dòng tiêu đề nằm lệch xuống vài dòng hoặc có thêm cột lạ cũng không sao.
- Mọi trang và bộ lọc cập nhật ngay. Thanh bên hiện ngày dữ liệu mới nhất và số file vừa tải lên.
- File không khớp mẫu export của kênh nào sẽ được báo tên kèm cảnh báo **"Chưa đưa vào dashboard"**, các file còn lại vẫn được gộp bình thường.
- Dòng có SKU chưa có trong danh mục sản phẩm bị loại và được báo số dòng. Hãy thêm sản phẩm mới vào `data/master/products.csv`.
- Trên bản chạy online (Streamlit Cloud), file tải lên chỉ nằm trong phiên của người tải: người xem khác không thấy, và tải lại trang hay app khởi động lại thì dữ liệu trở về như cũ. Muốn cập nhật cho mọi người xem, hãy đưa file vào thư mục `data/raw/` của repo (GitHub → *Add file* → *Upload files*); app tự chạy lại với dữ liệu mới.

## 3. Đọc dashboard

Thanh bên trái có 2 nhóm trang:

| Nhóm | Trang | Dùng để |
|---|---|---|
| Phân tích | Tổng quan | Theo dõi nhanh doanh thu, đơn, giá trị đơn, hủy/hoàn, chi phí quảng cáo; xu hướng và cơ cấu theo kênh; nhận định tự động; lịch doanh thu theo ngày; từ giá niêm yết đến doanh thu thuần; tăng trưởng so với tháng (tuần) trước |
| | Kênh bán | So sánh các kênh: quy mô, tỷ trọng theo thời gian, phân bố giá trị đơn, giờ mua sắm, số sản phẩm mỗi đơn, khung giờ đặt hàng, hủy & hoàn |
| | Sản phẩm | Danh mục, cơ cấu danh mục trong từng kênh, phân nhóm ABC, giá bán và số lượng bán, top sản phẩm, sản phẩm thường mua cùng nhau, bảng chi tiết |
| | Khu vực | Bản đồ 34 tỉnh/thành, top tỉnh, cơ cấu kênh theo vùng, bảng chi tiết |
| | Khách hàng | Doanh thu từ khách mới và khách quay lại; tỷ lệ khách mới mua lại trong 90 ngày; giữ chân theo tháng mua đầu; sau bao lâu khách mua lại; doanh thu tích lũy mỗi khách; nhóm khách RFM và gợi ý hành động |
| | Lợi nhuận | Lợi nhuận gộp, quảng cáo phân bổ, lãi sau quảng cáo, POAS; kênh nào lãi/lỗ sau quảng cáo; biên lãi theo tháng; kinh tế trên mỗi đơn; biên lãi theo sản phẩm, danh mục; bảng lãi lỗ |
| | Quảng cáo | Chi phí, CTR, CPC, ROAS theo nền tảng và chiến dịch, chi phí & ROAS từng chiến dịch, cơ cấu chi phí theo nền tảng, MER |
| Dữ liệu | Chất lượng dữ liệu | Xem lỗi đã phát hiện, cách xử lý, ví dụ trước/sau, danh sách file đã đọc |
| | Cập nhật dữ liệu | Tải file mới lên, xem dữ liệu đã thay đổi gì, tải bộ dữ liệu sạch (Excel/CSV) |
| | Hướng dẫn | Tóm tắt cách dùng ngay trong app |

**Bộ lọc** nằm ở đầu mỗi trang phân tích:
- Gồm khoảng thời gian, kênh bán, danh mục và vùng. Sản phẩm và tỉnh/thành nằm trong nút **Bộ lọc khác**.
- Ô để trống nghĩa là lấy tất cả.
- Bộ lọc **giữ nguyên khi chuyển trang**. Muốn bỏ hết, bấm **Đặt lại**.
- Dòng cuối thanh bộ lọc cho biết đang xem khoảng thời gian nào và những bộ lọc nào đang áp dụng.

**Bấm vào biểu đồ để lọc (lọc chéo):**
- Thẻ có nhãn xanh **Bấm để lọc** cho phép bấm thẳng vào biểu đồ: một thanh, một điểm, một ô hay một tỉnh trên bản đồ. Cả trang sẽ lọc theo phần tử vừa bấm. Ví dụ: bấm *TikTok Shop* ở biểu đồ cơ cấu kênh thì mọi biểu đồ khác chỉ còn số của TikTok Shop.
- **Bấm lại đúng phần tử đó** để bỏ lọc. Bấm một phần tử khác thì lọc chuyển sang phần tử mới.
- Lựa chọn được ghi vào thanh bộ lọc phía trên, nên vẫn giữ khi chuyển trang và bỏ được bằng **Đặt lại**.
- Biểu đồ vừa bấm vẫn hiện đủ các phần tử để so sánh: phần đang chọn đậm, phần còn lại mờ đi.
- Ô ở bảng *Cơ cấu danh mục trong từng kênh* (trang Sản phẩm) lọc cùng lúc theo danh mục và kênh.
- Lịch doanh thu theo ngày (Tổng quan) và nhóm khách RFM (Khách hàng) chỉ mở thẻ chi tiết ngay trong trang, không lọc các trang khác. Bấm lại hoặc bấm **Bỏ chọn** để đóng.

**Bản đồ (trang Khu vực):**
- **Bấm vào một tỉnh** để lọc cả dashboard theo tỉnh đó. Thẻ *Chi tiết* sẽ hiện doanh thu, đơn hàng và cơ cấu kênh của tỉnh.
- Bấm lại vào tỉnh đó hoặc bấm **Bỏ chọn tỉnh** để bỏ lọc.
- Màu càng đậm thì doanh thu càng cao. Thang màu dạng log nên các tỉnh nhỏ vẫn phân biệt được với nhau.

**Cách đọc một số biểu đồ**

| Biểu đồ | Cách đọc |
|---|---|
| Lịch doanh thu theo ngày (Tổng quan) | Mỗi ô là một ngày, cột là tuần, hàng là thứ. Ô càng đậm doanh thu càng cao, nhờ đó thấy ngay các ngày sale đôi và mùa Tết |
| Từ giá niêm yết đến doanh thu thuần (Tổng quan) | Bắt đầu từ giá trị niêm yết của mọi đơn đặt, trừ dần giảm giá, đơn hủy, hoàn trả để ra doanh thu thuần. Cho biết tiền "rơi" ở khâu nào |
| Tăng trưởng so với tháng trước (Tổng quan) | Cột xanh là tăng, cột đỏ là giảm. Khoảng chọn dưới 3 tháng thì so theo tuần |
| Phân bố giá trị đơn (Kênh bán) | Hộp chứa 50% số đơn ở giữa, vạch trong hộp là trung vị, râu từ 5% đến 95% số đơn, dấu ◆ là giá trị đơn trung bình |
| Mức độ tập trung doanh thu – ABC (Sản phẩm) | Đường càng cong lên sớm thì doanh thu càng dồn vào ít sản phẩm. Nhóm A tạo ra 80% doanh thu đầu, nhóm B 15% tiếp theo, nhóm C phần còn lại |
| Giá bán và số lượng bán (Sản phẩm), Chi phí và ROAS (Quảng cáo) | Mỗi bóng là một sản phẩm/chiến dịch, bóng càng lớn giá trị càng cao. Chiến dịch nằm dưới đường MER nên xem lại trước khi tăng ngân sách |
| Giữ chân khách theo tháng mua đầu (Khách hàng) | Mỗi hàng là nhóm khách mua lần đầu trong một tháng; ô *+k* là % khách của nhóm có mua ở tháng thứ k sau đó. Ô trống là chưa đủ thời gian quan sát. Hàng *Bình quân* gộp các nhóm theo số khách |
| Sau bao lâu khách mua lại (Khách hàng) | Mỗi cột là số đơn quay lại theo khoảng cách (tuần) từ đơn trước của cùng khách. Đỉnh cột cho biết thời điểm nên gửi nhắc mua lại |
| Doanh thu tích lũy mỗi khách (Khách hàng) | Bình quân mỗi khách mới mang lại bao nhiêu tiền sau k tháng, theo kênh có đơn đầu. Dùng để đặt trần chi phí có được một khách mới |
| Nhóm khách hàng RFM (Khách hàng) | Chia khách theo lần mua gần nhất (R), số đơn (F) và doanh thu (M). Bấm một nhóm để xem kênh và sản phẩm của nhóm; bảng bên cạnh có gợi ý hành động |
| Cấu trúc lãi/lỗ từng kênh (Lợi nhuận) | Mỗi thanh là 100% doanh thu thuần của kênh, chia thành giá vốn, phí sàn, quảng cáo và phần lãi (xanh). Kênh lỗ sau quảng cáo có chi phí vượt mốc 100% và phần lỗ (đỏ) nằm bên trái mốc 0 |
| Biên lãi sau quảng cáo theo tháng (Lợi nhuận) | Điểm dưới đường *Hòa vốn* là tháng kênh đó lỗ sau khi trừ quảng cáo |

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

**Khách hàng**

| Chỉ số | Cách tính |
|---|---|
| Khách | Mã người mua đã mã hóa, đếm riêng theo từng kênh: cùng một người mua trên 2 sàn được tính là 2 khách. Đơn không có mã người mua (hotline, khách vãng lai) vẫn tính doanh thu nhưng không tính vào phần khách hàng |
| Khách quay lại | Đơn thứ 2 trở đi của cùng một khách, xét trên toàn bộ lịch sử (khách đã mua trước khoảng chọn rồi quay lại cũng là khách quay lại) |
| Mua lại trong 90 ngày | Trong số khách có đơn đầu trong khoảng chọn và cách ngày dữ liệu cuối ít nhất 90 ngày, tỷ lệ khách có đơn thứ hai trong vòng 90 ngày |
| Giữ chân (cohort) | % khách mua lần đầu trong một tháng có đơn thành công ở tháng thứ k sau đó |
| Chu kỳ mua lại | Trung vị số ngày giữa hai đơn liền nhau của cùng một khách |
| Nhóm RFM | VIP: ≥ 4 đơn, mua gần nhất trong 60 ngày · Trung thành: ≥ 2 đơn, trong 90 ngày · Mới mua lần đầu: 1 đơn trong 45 ngày · Cần chăm sóc: ≥ 2 đơn, 90–180 ngày chưa quay lại · Mua một lần: 1 đơn, đã hơn 45 ngày · Đã rời bỏ: ≥ 2 đơn, hơn 180 ngày chưa quay lại |

**Lợi nhuận**

| Chỉ số | Cách tính |
|---|---|
| Giá vốn | Số lượng × giá vốn trong `data/master/products.csv` |
| Phí sàn & thanh toán | Doanh thu thuần × tổng tỷ lệ phí của kênh trong `data/master/channel_fees.csv` |
| Lợi nhuận gộp | Doanh thu thuần − giá vốn − phí sàn & thanh toán |
| Quảng cáo phân bổ | Chi phí quảng cáo gán theo kênh đích của chiến dịch (`data/master/campaigns.csv`). Chiến dịch chạy cho nhiều kênh được chia theo tỷ trọng doanh thu thuần. Khi lọc danh mục/sản phẩm, quảng cáo của kênh được chia theo tỷ trọng doanh thu của phần đang lọc |
| Lãi sau quảng cáo | Lợi nhuận gộp − quảng cáo phân bổ |
| POAS | Lợi nhuận gộp ÷ chi phí quảng cáo. Dưới 1x nghĩa là quảng cáo tốn hơn số lãi gộp nó mang về |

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

- **Thêm sản phẩm, đổi giá vốn:** `data/master/products.csv` (sku, tên, danh mục, giá niêm yết, `cost_price` là giá vốn).
- **Biểu phí sàn:** `data/master/channel_fees.csv`, mỗi dòng một loại phí của một kênh (`ty_le` là tỷ lệ trên doanh thu, vd. `0.05` = 5%). Số trong repo là giả định, hãy thay bằng biểu phí trong hợp đồng với sàn.
- **Kênh đích của chiến dịch quảng cáo:** `data/master/campaigns.csv` (`chien_dich`, `kenh_dich`). Kênh đích là một trong 4 kênh bán hoặc `Nhiều kênh`. Chiến dịch chưa khai báo được tính là `Nhiều kênh`.
- **Salt mã hóa mã khách:** biến môi trường `CUSTOMER_ID_SALT`. Khi dùng dữ liệu thật, đặt một chuỗi bí mật và giữ cố định; nếu đổi, mã khách đổi theo nhưng mọi chỉ số vẫn tính lại đúng.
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
- Username/email người mua được chuẩn hóa rồi mã hóa một chiều (SHA-256 + salt) ngay khi đọc file. Dữ liệu sạch, bảng và file tải về chỉ chứa mã khách như `SP-3f9a2c1b7d0e`, không chứa username hay email gốc. File thô trong `data/raw/` thì vẫn chứa thông tin gốc, nên cần được bảo vệ như dữ liệu khách hàng.
- Nếu cần chia sẻ qua internet, hãy deploy từ một **repo riêng tư (private)**. Không đưa dữ liệu thật lên repo công khai.
