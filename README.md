# OC11 Marketing Hub

Ứng dụng tiếng Việt cho chủ quán Ốc 11 chuẩn bị bài Facebook trên máy Windows riêng. Dữ liệu nằm trên máy. Sau khi cài, mọi thao tác đến bước xuất bài chạy ngoại tuyến. Chi phí dịch vụ hàng tháng là 0đ.

## Cài và mở trên Windows

1. Cài Python 3.12 hoặc 3.13 từ python.org, chọn cài **Python Launcher**. Tải mã nguồn và giải nén vào một thư mục riêng trên máy làm việc.
2. Khi có mạng, bấm đúp **Cai-dat.cmd** một lần để tạo môi trường Python và cài Pillow.
3. Bấm đúp **Chay-OC11.cmd**. Giữ cửa sổ lệnh mở khi sử dụng. Ứng dụng mở trình duyệt tại địa chỉ riêng trên `127.0.0.1` với cổng trống. Nếu trình duyệt chưa mở, sao chép địa chỉ được in trong cửa sổ lệnh.
4. Khi dùng xong, chờ thay đổi lưu xong rồi nhấn Ctrl+C trong cửa sổ lệnh. Lần sau mở lại **Chay-OC11.cmd**.

Các lệnh tương đương trong PowerShell ở thư mục đã giải nén:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

SQLite nằm ở `%LOCALAPPDATA%\OC11MarketingHub\hub.sqlite3`. Thư mục con `images\` chứa bản sao nguyên gốc của ảnh món và logo. Nội dung và JPEG đã duyệt nằm trong SQLite. Đóng ứng dụng rồi sao lưu cả thư mục **OC11MarketingHub** để giữ đủ dữ liệu. Có thể chọn thư mục dữ liệu riêng bằng `app.py --data "D:\DuLieuOC11"`.

## Tạo và đăng bài đầu tiên

1. Trong **Thực đơn**, thêm món, giá nguyên đồng, đơn vị bán và chọn **Còn bán**. Đây là nơi sửa giá.
2. Vào **Thư viện ảnh**, lưu logo, nhập ảnh món, ghi nguồn và xác nhận quyền dùng. Ảnh chưa xác nhận sẽ chờ tại thư viện.
3. Trong **Bài viết → Soạn bài**, chọn món, ảnh rồi bấm **Tạo nháp**. Chỉnh lời dẫn, lời mời, vùng cắt và dòng chữ trên ảnh. Xem nội dung cùng ảnh vuông rồi bấm **Duyệt bài**.
4. Bấm **Sao chép nội dung** và **Tải ảnh**. Dán nội dung và chọn JPEG trong Meta Business Suite khi có mạng. Nếu dữ kiện đổi, đọc lý do, kiểm tra bản cập nhật và duyệt lại. Với món ngừng bán hoặc ảnh bị thu hồi quyền, chỉ duyệt lại sau khi điều kiện thực tế đã được khôi phục, hoặc tạo bài mới với món và ảnh đủ điều kiện.
5. Nếu đã hẹn bài trên Meta rồi đổi giá, tự sửa hoặc hủy lịch bên Meta. Khi thấy bài đã xuất hiện trên Page, mở bài trong ứng dụng và chọn **Xác nhận đã đăng**. Có thể mở lại bản lưu ở **Bài viết**.

Để dùng thử 2–3 tuần, chuẩn bị 3 bài mỗi tuần. Với mỗi bài, ghi số phút từ lúc chọn món đến khi có nội dung và JPEG đã duyệt. So với thời gian làm thủ công cho món và ảnh tương đương sau 6–9 bài.

## Kiểm thử bằng dữ liệu giả

`python -m unittest discover -s tests -v` kiểm tra dữ kiện, quyền ảnh, trạng thái, ảnh xuất và lưu trữ. Bộ kiểm thử dùng thư mục tạm.

Kiểm thử giao diện tùy chọn cần Playwright và Chromium trên máy phát triển. Cài bằng `python -m pip install playwright` và `python -m playwright install chromium`, rồi chạy `python tests/browser_flow.py`. Có thể đặt biến `CHROMIUM` trỏ đến trình duyệt Chromium đã cài. Trên Linux có user namespace, chạy trọn luồng với mạng chỉ có loopback:

```sh
unshare -Urn sh -c 'ip link set lo up && python tests/browser_flow.py'
```
