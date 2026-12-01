# Thi thử 7: Đặt lịch khám qua UDP (client)

> **Thời gian: 120 phút cho cả server (bài *mock-clinic-udp*) và client (bài này).** Chỉ các test mẫu hiển thị chi tiết; các test còn lại chỉ báo đúng/sai.

Viết **client UDP** cho server đặt lịch khám ở bài *mock-clinic-udp*, chạy bằng:

```
./client <địa chỉ IP server> <cổng>
```

Người dùng **gõ trực tiếp các lệnh giao thức từ bàn phím** (`LOGIN <bệnh nhân>`, `SLOTS <bác sĩ>`,
`BOOK <bác sĩ> <HH:MM>`, `CANCEL <bác sĩ> <HH:MM>`, `MINE`, `QUIT`); không cần menu hay giao diện đồ họa.

## Chương trình làm gì

Địa chỉ IP không hợp lệ (`inet_addr` trả `INADDR_NONE`): in lỗi ra `stderr`, thoát mã **khác 0**. Sau đó, với
**từng dòng** đọc được từ `stdin`:

1. Bỏ `\n` cuối rồi `\r` cuối (nếu có). Dòng trống thì **bỏ qua**: không gửi, không in.
2. Gửi nội dung dòng (giữ nguyên mọi ký tự khác, kể cả dấu cách thừa) trong **một datagram**, không kèm `\n`.
3. Chờ datagram phản hồi tối đa **1 giây** (dùng `select` có `struct timeval`).
   - Có phản hồi: in **nguyên văn** nội dung datagram ra `stdout` (phản hồi của server đã gồm các dòng kết thúc bằng
     `\n`; nếu datagram không kết thúc bằng `\n`, kể cả datagram rỗng, thì in thêm một `\n`).
   - Hết 1 giây: UDP có thể mất gói, nên **gửi lại đúng datagram đó** và chờ thêm 1 giây. Tổng cộng tối đa **3 lần gửi**.
     Sau 3 lần vẫn không có phản hồi: in `TIMEOUT` và `\n`, rồi xử lý dòng tiếp theo.
4. Nếu dòng vừa xử lý là đúng `QUIT`: thoát mã `0` ngay sau khi in phản hồi (hoặc `TIMEOUT`), dù `stdin` còn dòng.

Hết `stdin`: thoát mã `0`. Một datagram là **trọn** một phản hồi (kể cả phản hồi nhiều dòng như `SLOTS`, `MINE`):
không chờ thêm, không ghép dòng như TCP.

## Ví dụ

`stdin`:
```
LOGIN bn01
BOOK D1 08:30
MINE
QUIT
```
`stdout` (server trả lời như bài *mock-clinic-udp*):
```
200 OK
200 OK
200 OK
D1|08:30
END
200 OK
```

## Ràng buộc
- Phản hồi có thể dài tới 8000 byte trong một datagram.
- Các lần gửi lại phải cách nhau **khoảng 1 giây** (bộ chấm chấp nhận 0.8–1.6 giây), không sớm hơn, không muộn hơn;
  đã nhận được phản hồi thì **không** gửi lại nữa.
- `select` có thể sửa `timeout`: đặt lại `tv_sec`/`tv_usec` và `FD_SET` lại **trước mỗi lần** gọi.

## Chỗ khác so với Thi thử 4
UDP không đảm bảo giao hàng: client phải tự **chờ có hạn** và **gửi lại**, thay vì đọc cho đủ dòng như TCP.
