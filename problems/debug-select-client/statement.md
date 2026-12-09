# Debug 5b: Client select (bàn phím + socket) bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 5a: Echo server dùng select bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Gõ vào một dòng thì chạy, nhưng lúc server gửi tin thì client không hiện gì cho đến khi tôi gõ tiếp."
> "Gõ vài dòng liên tiếp thì dòng sau không đến server, hoặc đến kèm rác."
> "Server đóng kết nối mà client không thoát, chạy hết CPU."
> "Client chỉ làm việc đúng một vòng rồi 'đơ'."

**Code khung có 4 lỗi.** Cả bốn lỗi đều thuộc vòng `select`: dựng tập fd, tham số đầu tiên, số byte gửi, và điều kiện thoát. Thử với `nc -l 9000` để điều khiển phía server bằng tay.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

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
