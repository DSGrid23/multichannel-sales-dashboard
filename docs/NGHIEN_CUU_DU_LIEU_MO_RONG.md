# Nghiên cứu: các dạng dữ liệu có thể đưa thêm vào dashboard

Tài liệu này rà soát dữ liệu dự án đang dùng, chỉ ra các câu hỏi kinh doanh chưa trả lời được, rồi đề xuất những nguồn dữ liệu nên bổ sung. Mỗi nguồn ghi rõ lấy ở đâu, cột nào cần có, mở ra phân tích gì và tốn bao nhiêu công sức.

> Tên cột trong các bảng dưới đây chỉ để tham khảo. Mỗi sàn đổi định dạng file export khá thường xuyên. Trước khi viết bộ đọc, cần lấy một file thật của client để đối chiếu, giống cách `ORDER_SOURCES` trong `src/pipeline.py` đang làm.

## 1. Hiện trạng

| Nhóm | Nguồn | Trường đang dùng |
|---|---|---|
| Đơn hàng | Shopee (xlsx), TikTok Shop, Lazada, Website (csv) | mã đơn, thời gian đặt, trạng thái, SKU, tên SP, số lượng, thành tiền, tỉnh/thành, tags (Website) |
| Quảng cáo | Facebook, Google, TikTok Ads | ngày, chiến dịch, chi phí, hiển thị, click, giá trị chuyển đổi |
| Danh mục | `products.csv`, `provinces.csv`, GeoJSON 34 tỉnh | SKU → tên, danh mục, giá niêm yết; tỉnh cũ → tỉnh mới, vùng |

**Đã có:** doanh thu, đơn, AOV, hủy/hoàn, MER/ROAS, xu hướng theo kênh, khung giờ, danh mục, bản đồ tỉnh, cặp sản phẩm mua cùng, mức giảm so với giá niêm yết.

**Chưa trả lời được** vì thiếu dữ liệu:

1. **Lãi hay lỗ?** Đang chỉ có doanh thu, chưa có giá vốn, phí sàn, phí vận chuyển. Một kênh có thể đứng đầu về doanh thu mà vẫn lãi ít nhất.
2. **Khách có quay lại không?** File đơn không có mã khách nên không tính được tỷ lệ mua lại, cohort, CLV hay RFM.
3. **Vì sao doanh thu tăng hoặc giảm?** Chưa có lượt truy cập và tỷ lệ chuyển đổi để biết do thiếu traffic hay do chuyển đổi kém.
4. **Có sắp hết hàng không?** Chưa có tồn kho.
5. **Khuyến mãi có hiệu quả không?** Chưa tách được phần giảm giá do voucher sàn, voucher shop hay giảm giá sản phẩm.
6. **Giao hàng có vấn đề ở đâu?** Chưa có đơn vị vận chuyển, thời gian giao, lý do hủy hay hoàn.

## 2. Khai thác thêm từ dữ liệu đang có (không cần file mới)

Các phân tích này làm được ngay, chỉ cần sửa `src/metrics.py` và `app.py`.

| Phân tích | Cách tính | Trang |
|---|---|---|
| Mức giảm giá theo kênh / SKU / tháng | `1 − amount ÷ (quantity × list_price)`, so sánh giữa các kênh | Kênh bán, Sản phẩm |
| Hiệu ứng ngày sale (1.1, 2.2 … 11.11, 12.12, payday 25) | Doanh thu ngày đôi so với trung bình 7 ngày trước | Tổng quan |
| Phân loại ABC sản phẩm | Xếp hạng SKU theo doanh thu cộng dồn: 80% / 15% / 5% | Sản phẩm |
| Tỷ lệ hủy/hoàn theo SKU và theo tỉnh | Tìm sản phẩm hay bị trả và tỉnh hay hủy đơn | Sản phẩm, Khu vực |
| Số SP / đơn, tỷ lệ đơn combo | Đếm SKU trong mỗi đơn, tỷ trọng đơn có SKU `GS*` | Sản phẩm |
| Dự báo doanh thu tháng | Xu hướng cộng mùa vụ theo tuần, hoặc thư viện Prophet/statsmodels | Tổng quan |
| Cảnh báo bất thường | Ngày có doanh thu hoặc tỷ lệ hủy lệch hơn 3σ so với trung bình trượt | Tổng quan |
| Độ trễ giữa quảng cáo và doanh thu | Tương quan chi phí QC ngày t với doanh thu ngày t+0…t+3 | Quảng cáo |

## 3. Nguồn dữ liệu mới nên bổ sung

Xếp theo thứ tự ưu tiên: giá trị cho quyết định kinh doanh trước, công sức sau.

### 3.1 Giá vốn và chi phí sàn: tính lợi nhuận (ưu tiên 1)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Giá vốn (COGS) theo SKU | Kế toán, file Excel nội bộ. Thêm cột `cost_price` vào `products.csv` hoặc tạo `product_costs.csv` có hiệu lực theo ngày | sku, giá vốn, ngày áp dụng |
| Báo cáo quyết toán / doanh thu sàn | Shopee: Tài chính → Doanh thu. TikTok Shop: Finance → Statements. Lazada: Finance → Account Statement | mã đơn, phí cố định, phí dịch vụ, phí thanh toán, phí vận chuyển người bán chịu, voucher shop, số tiền thực nhận |
| Phí cổng thanh toán, vận chuyển Website | Báo cáo của cổng thanh toán (VNPay, MoMo…) và đơn vị giao hàng (GHN, GHTK…) | mã đơn, phí, phí COD |

**Mở ra:** lợi nhuận gộp, lợi nhuận đóng góp (contribution margin) theo kênh, SKU và tỉnh; tỷ lệ phí sàn so với doanh thu; POAS (lợi nhuận ÷ chi phí QC) thay cho ROAS; chi phí QC tối đa cho phép trên mỗi đơn (break-even CPA).

**Ghép dữ liệu:** theo `channel + order_id`, đúng khóa pipeline đang dùng. Cần thêm một bảng `settlements` và bước đối soát: đơn có trong file đơn mà không có trong quyết toán, hoặc ngược lại, thì ghi vào nhật ký chất lượng dữ liệu.

### 3.2 Định danh khách hàng: giữ chân và giá trị vòng đời (ưu tiên 1)

| Dữ liệu | Lấy ở đâu | Lưu ý |
|---|---|---|
| Mã người mua | Shopee: cột "Người Mua" (username). TikTok/Lazada: buyer ID hoặc username. Website: email hoặc SĐT | Mỗi sàn có mã riêng nên chỉ tính mua lại trong từng kênh. Riêng Website có thể ghép SĐT với đơn COD |
| SĐT người nhận (nếu file có) | File đơn | **Băm (SHA-256 + salt) ngay trong pipeline**, không lưu số gốc, để đáp ứng Nghị định 13/2023 về bảo vệ dữ liệu cá nhân |

**Mở ra:** tỷ lệ khách mua lại, cohort giữ chân theo tháng mua đầu, CLV, phân khúc RFM (khách VIP, khách sắp rời bỏ), thời gian trung bình giữa hai lần mua theo danh mục (gợi ý thời điểm nhắc mua lại cho sản phẩm dùng hết như sữa rửa mặt, toner), tỷ trọng doanh thu từ khách mới và khách cũ.

### 3.3 Traffic và phễu chuyển đổi (ưu tiên 2)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Hiệu quả shop / sản phẩm | Shopee: Phân tích bán hàng. TikTok: Data Compass. Lazada: Business Advisor | ngày, SKU, lượt xem, khách truy cập, thêm vào giỏ, người mua, tỷ lệ chuyển đổi |
| Website | Google Analytics 4 (export hoặc BigQuery) | ngày, source/medium, campaign (UTM), sessions, add_to_cart, begin_checkout, purchase |

**Mở ra:** phễu Xem → Giỏ → Mua theo kênh và SKU; tách doanh thu thành traffic × tỷ lệ chuyển đổi × AOV để biết thay đổi đến từ đâu; tìm sản phẩm có nhiều lượt xem nhưng chuyển đổi thấp (vấn đề giá, ảnh hoặc review). Với Website, UTM cho phép ghép chiến dịch quảng cáo với đơn thật thay vì dùng con số chuyển đổi do nền tảng tự báo.

### 3.4 Tồn kho (ưu tiên 2)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Tồn kho theo ngày / tuần | Phần mềm kho (KiotViet, Sapo, Haravan…) hoặc file Excel. Kho fulfillment của sàn (Shopee FBS, Lazada FBL) | ngày, SKU, kho, số tồn, hàng đang về |

**Mở ra:** số ngày tồn còn lại dựa trên tốc độ bán 28 ngày gần nhất; cảnh báo sắp hết hàng; ước tính doanh thu mất do hết hàng (những ngày tồn = 0); hàng chậm luân chuyển; vòng quay tồn kho.

### 3.5 Khuyến mãi và voucher (ưu tiên 2)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Chi tiết giảm giá trên từng đơn | Thường có sẵn trong file đơn đầy đủ: Shopee có các cột voucher shop, voucher Shopee, combo, Xu; TikTok có seller discount và platform discount | mã đơn, loại giảm giá, số tiền |
| Lịch chương trình | Lịch nội bộ hoặc lịch mega sale của sàn | tên chương trình, ngày bắt đầu, ngày kết thúc, kênh, SKU tham gia |

**Mở ra:** chi phí khuyến mãi shop thực sự bỏ ra (phân biệt với phần sàn trợ giá); mức tăng doanh thu trong chương trình so với nền; hiệu ứng "rơi doanh thu" trước và sau ngày sale; đánh dấu ngày khuyến mãi trên biểu đồ xu hướng.

Cách nhanh nhất là **mở rộng `ORDER_SOURCES`** để đọc thêm các cột này từ file đơn đang nhập, không cần thêm loại file mới.

### 3.6 Vận chuyển, hủy và hoàn (ưu tiên 3)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Thông tin giao hàng | File đơn đầy đủ của sàn, báo cáo của đơn vị vận chuyển | đơn vị vận chuyển, ngày gửi, ngày giao, phương thức thanh toán (COD hay trả trước), phí ship |
| Lý do hủy / hoàn | File đơn hoặc báo cáo trả hàng của sàn | mã đơn, lý do, bên khởi tạo (người mua, người bán, hệ thống) |

**Mở ra:** thời gian giao trung bình theo tỉnh và đơn vị vận chuyển trên bản đồ; tỷ lệ giao thất bại của đơn COD theo tỉnh; phân loại lý do hoàn (lỗi sản phẩm, giao sai, đổi ý) để chuyển cho đúng bộ phận.

### 3.7 Livestream, video và affiliate (ưu tiên 3, quan trọng nếu TikTok Shop là kênh chính)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Nguồn nội dung của đơn | TikTok Shop: Data Compass (LIVE, video, product card), Affiliate orders. Shopee Live, Shopee Video | mã đơn, loại nội dung, tên creator, hoa hồng |
| Phiên live | Báo cáo LIVE | thời gian, người xem, GMV, đơn |

**Mở ra:** doanh thu theo live, video, affiliate và tìm kiếm tự nhiên; hiệu quả từng KOC/KOL (GMV ÷ hoa hồng); khung giờ live hiệu quả nhất; cộng hoa hồng affiliate vào chi phí marketing để MER phản ánh đủ chi phí.

### 3.8 Quảng cáo chi tiết hơn (ưu tiên 3)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Cấp nhóm quảng cáo / mẫu quảng cáo | Export từ Ads Manager theo ad set, ad, keyword | ngày, chiến dịch, nhóm, mẫu QC, chi phí, hiển thị, click, đơn |
| Quảng cáo trong sàn | Shopee Ads, TikTok GMV Max, Lazada Sponsored Solutions | ngày, chiến dịch, SKU, chi phí, GMV |
| Phân bổ theo tỉnh, độ tuổi, giới tính | Breakdown trong Ads Manager | vùng, độ tuổi, giới tính, chi phí, chuyển đổi |

**Mở ra:** quảng cáo trong sàn hiện chưa có trong dashboard nên MER theo kênh đang thiếu phần chi phí này. Ngoài ra: so sánh mẫu quảng cáo; đối chiếu chi phí QC theo tỉnh với doanh thu theo tỉnh trên bản đồ; theo dõi tần suất hiển thị và dấu hiệu mẫu QC bị nhàm (creative fatigue).

### 3.9 Đánh giá và chăm sóc khách hàng (ưu tiên 4)

| Dữ liệu | Lấy ở đâu | Cột chính |
|---|---|---|
| Đánh giá sản phẩm | Export đánh giá trên seller center | ngày, SKU, số sao, nội dung |
| Chỉ số shop | Shopee: Hiệu quả hoạt động. TikTok: Shop Health | tỷ lệ phản hồi chat, tỷ lệ giao trễ, điểm vi phạm |

**Mở ra:** điểm sao trung bình theo SKU theo thời gian; phân loại chủ đề đánh giá tiêu cực (có thể dùng LLM); tương quan giữa số sao và tỷ lệ chuyển đổi hoặc tỷ lệ hoàn.

### 3.10 Dữ liệu bên ngoài (tùy chọn)

- **Giá đối thủ** trên sàn: theo dõi giá của các SKU tương đương.
- **Lịch sự kiện:** ngày lễ, Tết âm lịch, ngày đôi của sàn. Dùng làm biến cho mô hình dự báo.
- **Kênh offline / B2B:** nếu có cửa hàng hoặc đại lý thì thêm như một kênh mới với file POS.

## 4. Thay đổi cần làm trong code

Kiến trúc hiện tại mở rộng được mà không phải viết lại:

1. **Nguồn cùng loại (thêm cột vào đơn):** thêm trường vào `fields` của `ORDER_SOURCES` (ví dụ `buyer_id`, `shop_voucher`, `carrier`, `cancel_reason`), giữ lại cột đó ở `_consolidate_orders`, rồi bổ sung `EXPORT_COLUMNS`.
2. **Loại dữ liệu mới (quyết toán, tồn kho, traffic):** tạo dict `*_SOURCES` mới cùng cơ chế `signature` để `classify()` tự nhận diện; viết hàm `clean_*` và `_consolidate_*` tương ứng; thêm bảng vào `DatasetResult` và vào file Excel xuất ra.
3. **Danh mục:** thêm `cost_price` vào `products.csv` (hoặc thêm file `product_costs.csv`) và một file `promotions.csv` cho lịch chương trình.
4. **Dữ liệu mẫu:** mở rộng `scripts/generate_sample_data.py` để sinh dữ liệu mô phỏng cho nguồn mới, vẫn cố ý làm "bẩn" như hiện tại.
5. **Kiểm thử:** thêm test vào `tests/test_pipeline.py` cho bộ đọc mới và cho bước đối soát giữa file đơn và file quyết toán.
6. **Bảo mật:** băm mã khách hoặc SĐT ngay khi đọc file và không đưa vào file xuất. Ghi rõ trong hướng dẫn rằng dữ liệu cá nhân không rời khỏi máy client.

## 5. Lộ trình đề xuất

| Giai đoạn | Nội dung | Trang mới hoặc mở rộng | Công sức ước tính |
|---|---|---|---|
| 1 | Phân tích thêm từ dữ liệu sẵn có (mục 2) | Tổng quan, Sản phẩm | 2–3 ngày |
| 2 | Giá vốn + quyết toán sàn → lợi nhuận, POAS | Trang mới **Lợi nhuận** | 4–6 ngày |
| 3 | Mã khách → mua lại, cohort, RFM | Trang mới **Khách hàng** | 3–5 ngày |
| 4 | Voucher, vận chuyển, lý do hủy (đọc thêm cột từ file đơn) | Kênh bán, Khu vực | 2–3 ngày |
| 5 | Tồn kho, traffic/phễu, livestream/affiliate, quảng cáo trong sàn | Trang mới **Tồn kho**, mở rộng Quảng cáo | 1–2 tuần |

Giai đoạn 2 và 3 nên làm trước vì trả lời hai câu hỏi chủ shop quan tâm nhất: **kênh nào thực sự có lãi** và **khách có quay lại không**. Cả hai chỉ cần thêm file mà client export được ngay từ seller center và kế toán.
