# Vừa gõ vừa nhận tin, dùng select cho bàn phím và socket

Viết **client** chạy bằng:

```
./relay_client <địa chỉ IP> <cổng>
```

Một tiến trình, một luồng (không `fork`, không `pthread`), dùng `select()` như `select_client.c`:

- Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát mã **khác 0**.
- Theo dõi **stdin** và **socket** cùng lúc bằng `select`:
  - stdin có dữ liệu → `read(STDIN_FILENO, ...)` rồi `send` đúng số byte vừa đọc cho server.
  - socket có dữ liệu → `recv` rồi in ra **stdout** (`fwrite` + `fflush`).
- stdin kết thúc (`read` trả `0`, tức `Ctrl+D`): `close` socket, thoát mã `0`.
- Server đóng kết nối (`recv` trả `0`): thoát mã `0`.

Dữ liệu trong bài này là văn bản, nên bạn không cần lo `0x00` hay hàng MB: chỉ cần **cả hai chiều chạy
độc lập với nhau**. Tin dở dòng (chưa có `\n`) vẫn phải hiện ra ngay, nên nhớ `fflush(stdout)`.

## Bộ chấm kiểm tra
Bộ chấm dựng server giả và kiểm tra:
- server gửi tin trong lúc stdin im lặng, tin phải hiện ra stdout **ngay**;
- gõ vào stdin trong lúc server im lặng, dòng phải đến server **ngay**;
- hai chiều xen kẽ nhiều lượt, đóng bằng EOF hoặc do server đóng.

## Bẫy hay gặp
- `fgets(stdin)` rồi mới `recv()`: server nhắn lúc bạn chưa gõ thì không thấy gì. Làm ngược lại thì chưa nhận được tin là không gõ được. Cái cần là **một** lời gọi chờ được cả hai.
- `select` ghi đè `fd_set`: mỗi vòng phải `FD_ZERO` rồi `FD_SET` lại cả `STDIN_FILENO` và socket.
- Tham số đầu của `select` là `max_fd + 1` (`max_fd` là fd lớn nhất trong hai fd), không phải `2`.
- stdin là fd số `0`, `FD_SET(STDIN_FILENO, ...)` dùng bình thường như với socket.
- Khi stdin EOF mà không thoát, `select` báo stdin sẵn sàng mãi và chương trình lặp bận 100% CPU.

## Vì sao có bài này
Phần "dựng `fd_set`, `max_fd + 1`, `FD_ISSET`" bạn đã làm với server ở *select-two-ports*. Ở đây chỉ đổi một fd
thành **bàn phím**. Bài *chat-client* thêm các chi tiết còn lại: byte tuỳ ý (`0x00`, tin dở dòng), dữ liệu lớn, server
reset và đóng trong lúc đang gõ.
