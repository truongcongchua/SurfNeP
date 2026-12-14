# Đề luyện tập giữa kỳ: Đặt vé xem phim qua TCP Socket

Xây dựng chương trình **Client–Server bằng C sử dụng TCP Socket** mô phỏng hệ thống đặt vé xem phim.

Server quản lý một phòng chiếu gồm **20 ghế**, đánh số từ 1 đến 20. Mỗi ghế có trạng thái `FREE` (còn trống) hoặc `BOOKED` (đã được đặt).

Danh sách tài khoản được khởi tạo sẵn trên server: `user01` … `user32`, mật khẩu `1`. (*)

Chạy chương trình: (*)

```
./server <cổng>
./client <ip> <cổng>
```

## Giao thức

Mỗi yêu cầu và mỗi phản hồi là **một dòng** kết thúc bằng `\n`. **Server không gửi lời chào**: client gửi lệnh trước.

| Lệnh | Chức năng | Phản hồi thành công |
|---|---|---|
| `LOGIN <user> <pass>` | Đăng nhập | `200 OK` |
| `LIST` | Xem trạng thái các ghế | `200 OK 1:FREE,2:BOOKED,...,20:FREE` |
| `BOOK <seat1> [seat2] ...` | Đặt một hoặc nhiều ghế | `200 OK` (*) |
| `QUIT` | Thoát | `200 OK`, rồi đóng kết nối (*) |

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại, sai số tham số, số ghế ngoài 1–20 hoặc không phải số, một ghế lặp lại trong lệnh (`BOOK 3 3`) (*) |
| `401 UNAUTHORIZED` | Sai tài khoản/mật khẩu, hoặc dùng `LIST`/`BOOK` khi chưa đăng nhập |
| `409 CONFLICT <các ghế trùng>` | Có ghế đã được đặt. Chỉ in những ghế bị trùng, ví dụ `409 CONFLICT 3` hoặc `409 CONFLICT 3 5` |
| `409 CONFLICT ACCOUNT_IN_USE` | Tài khoản đang đăng nhập ở client khác |
| `409 CONFLICT ALREADY_LOGGED_IN` | Kết nối này đã đăng nhập rồi |
| `500 SERVER_ERROR` | Lỗi server, gồm cả khi đã đủ 32 client: gửi rồi đóng kết nối mới (*) |

Thứ tự kiểm tra: `400` → `401` → `409`. (*)

## Yêu cầu

- Phải `LOGIN` trước khi dùng `LIST` và `BOOK`.
- Một tài khoản chỉ đăng nhập trên **một client**.
- Một lệnh `BOOK` có thể đặt một hoặc nhiều ghế.
- Một ghế chỉ được đặt **một lần**.
- Nếu có bất kỳ ghế nào trong lệnh `BOOK` đã được đặt thì **toàn bộ lệnh thất bại**, không ghế nào thay đổi.
- Khi nhiều client cùng đặt một ghế, chỉ **một client** thành công.
- Server hỗ trợ tối đa **32 client đồng thời** bằng `pthread`, `select()`, `poll()` hoặc tương đương.
- Khi client `QUIT` hoặc mất kết nối, server giải phóng trạng thái đăng nhập. **Ghế đã đặt vẫn giữ `BOOKED`.**

Không yêu cầu database, file hay giao diện đồ họa.

## Ví dụ

```
C: LOGIN user01 1
S: 200 OK
C: BOOK 3 5
S: 200 OK
C: BOOK 5 6 3
S: 409 CONFLICT 3 5
C: LIST
S: 200 OK 1:FREE,2:FREE,3:BOOKED,4:FREE,5:BOOKED,6:FREE,...,20:FREE
C: QUIT
S: 200 OK
```

Ghế trùng được in theo số ghế tăng dần. (*)

---

(*) Đề gốc không nói, đây là quy ước tạm chọn để luyện tập.
