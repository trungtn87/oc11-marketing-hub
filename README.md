# Ốc 11 · Marketing Hub

Chuẩn bị nội dung Facebook cho quán ăn tại chỗ. Chọn chủ đề và ảnh hoặc video, xem trước, duyệt rồi chuyển sang Meta Business Suite để đăng. Bài mới mặc định ẩn giá. Có thể bắt đầu ngay với ảnh quán, chưa cần nhập món hoặc logo.

## Cài đặt và cập nhật trên Windows

1. Dùng máy làm việc riêng. Cài Python 3.12 hoặc 3.13 kèm Python Launcher. Tải mã nguồn và giải nén ra thư mục riêng.
2. Nếu nâng cấp, đóng bản cũ rồi sao lưu cả thư mục `%LOCALAPPDATA%\OC11MarketingHub` trước khi chạy. Nếu đã dùng `--data`, sao lưu đúng thư mục đó. Lần đầu mở, ứng dụng tự bổ sung cột SQLite, chuyển ảnh đơn thành danh sách và giữ nguyên bản duyệt, JPEG và lịch sử cũ. Chỉ dùng một phiên bản ứng dụng trên cùng thư mục dữ liệu.
3. Khi có mạng, bấm đúp **Cai-dat.cmd** ngay cả khi đã cài bản cũ. Bước này cài Pillow và imageio-ffmpeg kèm FFmpeg cho Windows x64.
4. Bấm đúp **Chay-OC11.cmd**. Giữ cửa sổ lệnh mở. Nếu trình duyệt chưa tự mở, dán địa chỉ 127.0.0.1 trong cửa sổ lệnh vào Chrome hoặc Edge.
5. Chờ lưu hoặc dựng video xong. Nhấn Ctrl+C trong cửa sổ lệnh khi dùng xong. Các lần sau chỉ cần mở **Chay-OC11.cmd**. Sau khi cài, các bước soạn, duyệt và xuất thực hiện ngoại tuyến.

Lệnh PowerShell tương đương trong thư mục mã nguồn

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Dữ liệu gồm `hub.sqlite3`, thư mục `images` chứa tư liệu gốc, logo và ảnh đại diện video, `renders` chứa bản xem trước và bản xuất đã duyệt. Sao lưu hoặc khôi phục cả thư mục khi ứng dụng đã đóng. Muốn dùng nơi lưu khác, chạy `.\.venv\Scripts\python.exe app.py --data "D:\DuLieuOC11"`.

## Chuẩn bị một lần

- **Cài đặt** — Chọn logo có nền trong suốt nếu muốn. Điền địa chỉ, giờ mở cửa và số điện thoại. Các dòng bỏ trống được ẩn. Mở từng mẫu để sửa lời dẫn và lời mời, rồi bấm **Lưu cài đặt**. Thay mẫu áp dụng cho lần tạo bài tiếp theo.
- **Thực đơn → Thêm món** — Nhập tên món, đơn vị và trạng thái còn bán. Giá nội bộ có thể để trống. Nếu hai cửa sổ sửa cùng món, lần lưu sau sẽ bị chặn. Đóng hộp sửa, bấm lại **Thực đơn** và mở phiên bản mới.
- **Kho tư liệu → Nhập tư liệu** — Chọn một hoặc nhiều tệp có cùng nguồn và quyền sử dụng. Chọn nhóm Món ăn, Không gian, Bếp, Khách tại quán hoặc Khác. Có thể gắn món. Ghi nguồn rồi xác nhận quyền dùng. Tệp chờ xác nhận chỉ hiện trong kho. Bấm **Thu hồi quyền** để chặn xuất các bài liên quan chưa đăng.
- Ảnh hỗ trợ JPEG, PNG, WebP đến 21 MB và 32 megapixel. Video hỗ trợ MP4, MOV, WebM. Nhạc hỗ trợ MP3, WAV, M4A, AAC. Mỗi tệp video hoặc nhạc tối đa 1 GB. Với HEIC, xuất JPEG trước khi nhập.

## Hồ sơ thương hiệu và ảnh mẫu

1. Trong **Cài đặt → Hồ sơ quán**, nhập tên, logo, thông tin liên hệ. Mở **Khách hàng, dịch vụ và liên kết** để lưu đối tượng khách, cách phục vụ, điểm đặc trưng, dịch vụ có thật, Fanpage và Google Maps. Điền **Giọng văn**, **Nên viết**, **Cần tránh**, rồi bấm **Lưu cài đặt**.
2. Trong **Thực đơn → Sửa món → Hồ sơ món ăn**, nhập nhóm món, nguyên liệu, hương vị, cách chế biến, đặc điểm nhận biết và ý tưởng chụp hoặc viết. Để trống thông tin chưa rõ. Có thể tạo hồ sơ mới ngay khi thêm món.
3. Bấm **Thêm ảnh mẫu** cạnh món, chọn ảnh tĩnh, ghi nguồn và xác nhận quyền. Nên chọn 3–5 ảnh rõ món ở các góc khác nhau. Để tận dụng ảnh có sẵn, vào **Kho tư liệu → Phân loại**, gắn món và đánh dấu **Ảnh mẫu của món**. Bỏ dấu khi muốn dùng lại ảnh để đăng. Đổi phân loại sẽ đưa các bài đã duyệt dùng ảnh đó về nháp. Bài đã đăng vẫn giữ nguyên.
4. Khi soạn, chọn món và ảnh đăng bài. Mở **Tham khảo khi viết bài** để đối chiếu đặc điểm món, ảnh mẫu và văn phong. Nội dung tham khảo chỉ hiện trong trình soạn. Ảnh mẫu được loại khỏi bộ chọn đăng bài. Bản này lưu hồ sơ cục bộ, việc nhận diện ảnh và viết bài bằng AI thuộc giai đoạn sau.
5. Vào **Cài đặt → Mở thư mục** trên Windows để xem các tệp Markdown. **Đồng bộ lại** tạo lại tệp từ dữ liệu đã lưu. Chỉnh hồ sơ trong ứng dụng vì các tệp này được tạo lại mỗi khi lưu.
6. **Tải hồ sơ ZIP** xuất bản di động gồm hồ sơ quán, logo, quy tắc, sáu mẫu viết, món còn bán và ảnh mẫu có quyền dùng. Hub loại trường giá nội bộ, ảnh đăng, clip, nhạc và lịch sử khỏi ZIP. Những gì nhập vào ô văn bản tự do được giữ nguyên. Sau khi thu hồi quyền, cần tải lại ZIP nếu muốn dùng bản mới.

Thư mục mặc định là `%LOCALAPPDATA%\OC11MarketingHub\HoSo`. Nếu dùng `--data`, Hub tạo `HoSo` dưới thư mục đã chọn. Các nhóm từ `01_ThuongHieu` đến `08_XuatBan` lưu hồ sơ, danh sách món, không gian, hậu trường, khách, tài nguyên, mẫu viết và bài đã đăng. Mỗi món có mã ổn định như `02_MonAn/Mon-0001`. Mở `danh_sach.md` để tra cứu tên. Hub chép logo và ảnh mẫu có quyền vào hồ sơ. Các tệp Markdown liên kết tới ảnh thực tế, video và bản dựng để tiết kiệm dung lượng. Sao lưu cả thư mục dữ liệu khi chuyển máy.

## Soạn bài ảnh hoặc album

1. Vào **Bài viết → Soạn bài** hoặc bấm gợi ý Thứ Ba, Thứ Năm, Thứ Bảy. Đây là lối tắt chọn chủ đề. Chọn một trong sáu mẫu gồm kích thích vị giác, gây tò mò, rủ rê bạn bè, thời tiết, hậu trường và không khí tại quán.
2. Chọn một món hoặc **Không gắn món**. Với bài có nhiều món, chọn **Không gắn món** để chọn ảnh từ cả kho. Bấm các ảnh theo thứ tự đăng. Bấm lại ảnh để bỏ chọn rồi chọn lại nếu cần đổi thứ tự. Bấm **Tạo nháp**.
3. Sửa lời dẫn và lời mời. Kiểm tra cả phần chân bài trong ô nội dung. Mẫu **Gây tò mò** mặc định giấu tên món. Dùng **Đổi món và tư liệu** để chọn lại ảnh, kể cả khi một ảnh cũ đã bị thu hồi quyền.
4. Chọn khung 1:1 (1080 × 1080), 4:5 (1080 × 1350) hoặc 9:16 (1080 × 1920). Cả album dùng cùng tỷ lệ. Bấm từng ảnh nhỏ để chỉnh riêng. Kéo ảnh rồi thả hoặc mở **Chỉnh vùng cắt** để phóng và dịch ảnh. Ảnh gốc được giữ nguyên.
5. Có thể bật riêng tên món trên ảnh, giá trên ảnh, tên món trong bài và giá trong bài. Muốn chèn giá vào lời dẫn hoặc lời mời, dùng `{price}` và tắt dòng giá riêng nếu muốn tránh lặp. Các cách gõ giá trực tiếp phổ biến như 85k hoặc 85.000đ sẽ bị chặn. Kiểm tra thủ công chữ có sẵn trong ảnh và lời thoại trong video.
6. Chờ lưu xong và kiểm tra các ảnh. Bấm **Duyệt bài**, **Sao chép nội dung**, rồi **Tải ảnh** hoặc **Tải album ZIP**. Giải nén ZIP trước khi chọn ảnh trên Meta, theo thứ tự 001, 002, 003…

## Soạn video dọc

1. Nhập video và nhạc nếu cần. Chọn một video trong màn hình soạn. Video thay thế nhóm ảnh đã chọn. Khung ban đầu là 9:16.
2. Nhập giây bắt đầu, giây kết thúc (bỏ trống để chạy đến cuối). Ví dụ, từ 3 đến 15 sẽ lấy 12 giây. Có thể thêm một dòng chữ cố định trong suốt đoạn, bật tên món và chọn nhạc trong kho. Nhạc lặp ở mức 25% âm lượng gốc của bản nhạc. Bật **Tắt âm thanh gốc** nếu chỉ muốn nghe nhạc.
3. Chỉnh khung bằng thanh trượt rồi bấm **Tạo bản xem trước**. Đợi máy dựng xong, xem lại hình và tiếng. Khi trình duyệt thiếu bộ giải mã MP4, ứng dụng tạo thêm bản WebM nhẹ để xem. Sau khi sửa khung hoặc nhạc, dựng lại trước khi duyệt.
4. Bấm **Duyệt bài → Tải video** để lấy MP4 H.264. Âm thanh nếu có được xuất thành AAC. Với video dài hoặc máy chậm, thử cắt đoạn ngắn hơn nếu quá 20 phút xử lý.

## Đăng và dùng lại bài

- Dán chữ và chọn tệp đã xuất trong Meta Business Suite để tự đăng hoặc hẹn giờ. Khi bài đã hiện trên Page, quay lại Hub và bấm **Xác nhận đã đăng**. Việc tải tệp vẫn giữ trạng thái **Đã duyệt**.
- Hub kiểm tra lại ở mỗi lần sao chép, tải tệp hoặc xác nhận. Đổi giá hay đơn vị chỉ yêu cầu duyệt lại bài có dùng giá. Đổi logo, chân bài, ngừng bán, thu hồi quyền hoặc sửa bài cũng có thể yêu cầu duyệt lại. Tệp đã tải và bài đã hẹn trên Meta cần sửa hoặc hủy trực tiếp tại Meta.
- Vào **Bài viết → Mở bài → Nhân bản thành nháp** để dùng lại bài đã đăng. Bản mới lấy dữ kiện hiện tại và giữ lại lựa chọn hiển thị của bài cũ. Chọn lại tư liệu nếu quyền dùng đã hết. Bài đã đăng giữ nguyên chữ và hình đã duyệt.

## Theo dõi đợt thử

Thử 6–9 bài trong 2–3 tuần. So sánh thời gian từ lúc chọn tư liệu đến lúc có đủ chữ và tệp đăng được với cách làm thủ công cùng đầu ra. Ghi giờ dựng và bảo trì riêng.

| Ngày | Dạng bài | Phút dùng Hub | Phút làm thủ công | Vướng mắc |
|---|---|---:|---:|---|
| … | Album 3 ảnh | | | |

## Kiểm thử dành cho người phát triển

Chạy `python -m unittest discover -s tests -v` để kiểm tra dữ liệu, nâng cấp, duyệt, album, video và lịch sử. Kiểm thử video cần FFmpeg. Để kiểm thử trình duyệt, cài `python -m pip install playwright`, chạy `python -m playwright install chromium`, rồi `python tests/browser_flow.py`. Có thể đặt biến `CHROMIUM` trỏ tới trình duyệt đã cài. Các ca dùng dữ liệu tạm và chặn yêu cầu từ trang tới địa chỉ ngoài 127.0.0.1.
