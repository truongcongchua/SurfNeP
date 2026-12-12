# Dự án: ghi log có che mật khẩu và token

Đề bài của project yêu cầu server **ghi mọi dòng gửi và nhận** vào file log (1 điểm), nhưng log không được chứa mật khẩu, token, link thanh toán hay số giấy tờ.
Bài này thêm tầng log (`server/core/log.c`) vào khung server của `proj-hello-server`; hãy dùng lại `log_redact` và `log_extract_command` của bài `proj-log-redact`.

Chạy: `./server <cổng> <max_clients> <hold_seconds> <log_file>` — bài trước cộng thêm tham số thứ 4 là đường dẫn file log (project đọc `LOG_FILE` từ môi trường).
Mọi hành vi của `proj-hello-server` giữ nguyên (HELLO, PING, QUIT, các mã lỗi, giới hạn client).

## Định dạng log

File mở ở chế độ **nối thêm** (nội dung cũ được giữ). Mỗi sự kiện **đúng một dòng**:

```
<giờ> <nội dung>
2026-12-10T14:03:22+07:00 fd=5 127.0.0.1:53412 CONNECT
2026-12-10T14:03:22+07:00 fd=5 127.0.0.1:53412 RECV LOGIN|2|hien|***
2026-12-10T14:03:22+07:00 fd=5 127.0.0.1:53412 SEND RES|2|100|OK|7|hien|0|***
2026-12-10T14:03:30+07:00 fd=5 127.0.0.1:53412 CLOSE
```

- `<giờ>`: giờ địa phương dạng ISO 8601 **có độ lệch múi giờ** `±HH:MM` (có dấu `:`), ví dụ `2026-12-10T14:03:22+07:00`. Dùng `localtime_r` + `tm_gmtoff` (`strftime("%z")` ra `+0700` không có `:`).
- `fd=<n>`: `fd` của kết nối trong server; `<ip>:<cổng>`: địa chỉ **của client** (`accept` trả về, đổi bằng `inet_ntop`/`ntohs`).
- `CONNECT` ngay khi nhận kết nối; `CLOSE` khi kết nối kết thúc (client đóng, reset, QUIT, hoặc server đóng).
- `RECV <dòng>`: mỗi yêu cầu nhận được; `<dòng>` là **dòng thô** (chưa tách trường, chưa giải `%XX`, không có LF/CR cuối) sau khi đã **che**.
- `SEND <dòng>`: mỗi phản hồi gửi đi (kể cả `RES|0|...`), cũng đã che.
- Dòng quá dài (`RES|0|303`): chỉ ghi một dòng `RECV (dòng quá dài, bỏ qua)` (nội dung bắt đầu bằng `(`), **không** chép nội dung.
- Dòng log của khởi động (ví dụ `Server chạy ở cổng ...`) có dạng tự do nhưng vẫn bắt đầu bằng `<giờ>`; trong log không được có dòng nào sai khuôn.
- **Byte điều khiển** (`< 0x20`, `0x7F`) trong dòng bị thay bằng `?` (để client không giả được dòng log khác hay mã màu terminal — *log injection*, CWE-117). `%0A` là chữ thường nên giữ nguyên.
- Phải **đẩy ngay xuống file** (`fflush`) sau mỗi dòng: chương trình chết đột ngột cũng không mất dòng cuối.
- Nhiều luồng ghi cùng lúc: **mỗi lời gọi ra đúng một dòng**, các dòng không chen vào nhau (giữ một mutex trong suốt lần ghi).

## Che dữ liệu nhạy cảm

Dùng đúng bảng của `proj-log-redact`: `REGISTER` trường 4, `LOGIN` trường 3, `RESUME` trường 2, `BOOK` trường `9 + 5k`; phản hồi `100` của `LOGIN`/`RESUME` trường 7, của `PAY` trường 4, của `TICKET` trường 7.
Điều quan trọng ở bài này:

- **Lấy tên lệnh trước khi `codec_split`** (`codec_split` sửa trực tiếp dòng, thay `|` bằng `\0`): gọi `log_extract_command` lên dòng thô, ghi log, rồi mới tách.
- **Bộ chấm gửi `LOGIN`, `REGISTER`, `RESUME`, `BOOK` dù server chưa hỗ trợ** (trả `301`): mật khẩu vẫn phải bị che trong log. Tên lệnh viết thường, lẫn hoa thường, `LOG%49N`, `%4cOGIN` đều bị che.
- Phản hồi che theo **tên lệnh của yêu cầu đang trả lời** (`RES` không mang tên lệnh); lỗi trước khi đọc được lệnh thì dùng tên lệnh đã tách từ dòng thô.
- Che xong, không còn chỗ thì ghi `<lệnh>|***`, không ghi dở.

## Bộ chấm kiểm tra

Bộ chấm chạy server, gửi lệnh, đọc **file log** (cùng thư mục chạy) rồi kiểm tra: dòng đầu tiên của kết nối là `CONNECT` với đúng `ip:cổng` của client; `RECV/SEND` xen kẽ đúng thứ tự;
`fd` nhất quán; mật khẩu/token/số giấy tờ không xuất hiện ở bất cứ đâu trong file; giờ ISO đúng khuôn và gần giờ thật; byte điều khiển bị thay; dòng 50 KB không vào log;
file cũ không bị cắt; tên file từ tham số; log đã nằm trong file ngay khi nhận phản hồi; 30 client × 60 dòng đồng thời không mất, không dính, không lộ dòng nào.

## Ví dụ

Client gõ `LOGIN|2|hien|MatKhau123` (server chưa có `LOGIN` nên trả `301`). Log ghi: `... RECV LOGIN|2|hien|***` rồi `... SEND RES|2|301|Lệnh không tồn tại`.

## Kiến thức nền

Hai lỗi thường gặp: ghi log **trước khi che** (dữ liệu nhạy cảm đã nằm trong file), và ghi log **sau khi `codec_split`** (dòng chỉ còn trường đầu vì `|` bị thay bằng `\0`).
Khóa log phải giữ trong suốt `fprintf` + `fflush`; không giữ khóa này khi đang `send` (client chậm không được làm cả server chờ).
