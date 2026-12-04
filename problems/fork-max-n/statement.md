# Echo server đa tiến trình tối đa N client

> Dạng đề giữa kỳ *"server TCP phục vụ tối đa N client"* làm bằng `fork`. Khác bản `select` / `pthread`: mỗi client nằm trong
> **một tiến trình riêng**, các tiến trình **không dùng chung biến**, nên các con không thể tự trừ vào một bộ đếm chung.
> Việc đếm do **tiến trình cha** làm, dựa vào `SIGCHLD`.

Viết server chạy bằng `./server <cổng> <N>` (1 ≤ N ≤ 50). Mỗi client được phục vụ bởi **một tiến trình con** (`fork`).
**Không được dùng:** `select`, `poll`, `epoll`, `pthread`.

## Kết nối
- Client mới khi số client đang kết nối **nhỏ hơn N**: gửi `WELCOME`.
- Đã đủ `N` client: gửi `FULL` rồi đóng kết nối đó ngay (không tính vào N, **không `fork`** cho nó).
- Client rời đi (gửi `QUIT` hoặc đóng đột ngột) thì tiến trình con kết thúc và giải phóng một chỗ.

## Lệnh (mỗi lệnh là một dòng kết thúc bằng `\n`, bỏ `\r` cuối dòng)

| Lệnh | Phản hồi |
|---|---|
| `PING` | `PONG` |
| `QUIT` | `BYE` rồi đóng kết nối |
| dòng khác (kể cả dòng rỗng) | `ECHO <dòng đó>` |

(Không có `COUNT` như ở `echo-max-n`: tiến trình con không biết số client hiện tại, trừ khi dùng IPC mà bài này không đòi.)

## Ví dụ (N = 2)

```
C1 kết nối       → WELCOME
C1: hello        → ECHO hello
C2 kết nối       → WELCOME
C2: PING         → PONG
C3 kết nối       → FULL (bị đóng)
C1: QUIT         → BYE
C3 kết nối lại   → WELCOME   (sau khi tiến trình con của C1 đã kết thúc)
```

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài tối đa 1000 byte (không tính `\n`), không chứa byte `0x00`. Lệnh phân biệt hoa thường và phải khớp
  **nguyên dòng**: `PING ` (thừa dấu cách) hay `ping` là dòng thường → `ECHO ...`.
- Dòng có thể bị cắt thành mảnh 1 byte, hoặc tới 1000 dòng dính nhau trong một lần gửi. Nếu `QUIT` nằm giữa khối, xử lý các
  dòng trước nó, gửi `BYE`, đóng và bỏ phần còn lại.
- `N` từ 1 tới 50. Client bị `FULL` phải được **đóng ngay** và không chiếm chỗ. Chỗ được trả lại khi con kết thúc, dù client
  `QUIT`, đóng thường, hay mất kết nối đột ngột (RST). Bộ chấm chờ khoảng 0,1 giây giữa lúc client rời đi và lúc xin vào lại.
- Bộ chấm đếm **zombie** sau khi hàng chục client rời đi (kể cả 30 client rời đi cùng một lúc).
- Chạy với giới hạn **256 file descriptor** và giới hạn số tiến trình: bộ chấm cho 300 client lần lượt vào-ra, 300 kết nối
  liên tiếp bị `FULL`. Tiến trình cha **phải `close(fd)` của client** sau khi `fork`.

## Ba cái bẫy
1. **Đếm sai chỗ.** Con làm `active--` rồi thoát: cha không thấy gì vì mỗi tiến trình có **bản sao riêng** của `active`. Cha phải
   đếm: tăng khi `fork`, giảm trong handler `SIGCHLD`.
2. **Zombie và `SIGCHLD` bị gộp.** Handler phải `while (waitpid(-1, NULL, WNOHANG) > 0)` và mỗi lần `waitpid` thành công thì
   giảm đúng một chỗ. Nếu chỉ `waitpid` một lần, các con thoát cùng lúc để lại zombie và chỗ không bao giờ được trả.
3. **Mất cập nhật giữa handler và vòng chính.** `active++` (vòng chính) và `active--` (handler) trên cùng một biến có thể chen nhau
   giữa chừng và làm mất một lần cập nhật. Cách an toàn nhất: dùng **hai biến, mỗi biến một bên ghi** (`started`, `reaped`),
   số client đang phục vụ là `started - reaped`. (Khai báo `volatile`.)

Ngoài ra: `accept` có thể trả `-1` với `errno == EINTR` vì bị `SIGCHLD` cắt ngang, chỉ cần `continue`.

## Gợi ý
- Bản `select` (`echo-max-n`) đếm bằng một mảng; bản `pthread` (`thread-max-n`) đếm bằng biến chung + mutex; bản `fork` này
  đếm bằng **số con còn sống**. So sánh ba cách khi ôn thi.
