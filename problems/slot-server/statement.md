# Server cấp số chỗ (slot) cho tối đa N client

> Bài này đứng giữa `select-online-count` và `echo-max-n`. Thay vì chỉ **đếm** client, server phải **quản lý một bảng chỗ**:
> mỗi client giữ một chỗ có số riêng, chỗ được trả lại khi client rời đi và được cấp lại cho người sau. Đúng kỹ năng mà đề
> *"server phục vụ tối đa N client"* cần.

Viết server chạy bằng `./server <cổng> <N>` (1 ≤ N ≤ 50). Dùng `select()` (như `select_server.c`) hoặc đa luồng
(không dùng `fork`; nếu dùng luồng, bảng chỗ là dữ liệu dùng chung nên phải khóa `mutex`).

## Kết nối
- Có ít nhất một chỗ trong `1 … N` còn trống: cấp **số nhỏ nhất còn trống** và gửi `SLOT <số chỗ>`.
- Đã đủ `N` chỗ: gửi `FULL` rồi đóng kết nối đó ngay (không chiếm chỗ).
- Client rời đi (`QUIT`, đóng thường, hoặc mất kết nối đột ngột) thì **trả chỗ** của nó. Người đến sau nhận lại số nhỏ nhất đang trống.

## Lệnh (mỗi lệnh là một dòng kết thúc bằng `\n`, bỏ `\r` cuối dòng)

| Lệnh | Phản hồi |
|---|---|
| `WHO` | `YOU <số chỗ của chính client này>` |
| `LIST` | `USED <các số chỗ đang có người, tăng dần, cách nhau một dấu cách>` (ví dụ `USED 1 3 4`) |
| `QUIT` | `BYE` rồi đóng kết nối |
| bất cứ thứ gì khác (kể cả dòng rỗng, `who`, `WHO `) | `ERR` |

## Ví dụ (N = 3)

```
A kết nối      → SLOT 1
B kết nối      → SLOT 2
C kết nối      → SLOT 3
D kết nối      → FULL (bị đóng)
B: QUIT        → BYE
E kết nối      → SLOT 2          (không phải SLOT 4!)
E: LIST        → USED 1 2 3
A đóng đột ngột; C: LIST → USED 2 3
F kết nối      → SLOT 1
```

## Ràng buộc và bộ chấm kiểm tra
- `N` từ 1 tới 50. Số chỗ **bắt đầu từ 1**. Luôn cấp số nhỏ nhất còn trống, không phải chỗ vừa được trả gần nhất,
  cũng không phải một bộ đếm tăng dần.
- Lệnh phân biệt hoa thường và khớp **nguyên dòng**. Dòng tối đa 1000 byte, không chứa byte `0x00`.
- Lệnh có thể bị cắt từng byte, hoặc nhiều lệnh dính nhau; `QUIT` giữa khối thì xử lý các lệnh trước, trả `BYE`, đóng và bỏ phần sau.
- Bộ chấm chờ khoảng 0,1 giây giữa lúc một client rời đi và lúc client khác xin vào; khi hơn `N` client kết nối cùng một lúc thì
  chỉ yêu cầu mỗi chỗ `1 … N` được cấp **đúng một lần**.
- Chương trình chạy với giới hạn **256 file descriptor**: bộ chấm cho 300 phiên liên tiếp và 200 kết nối bị `FULL`.

## Bẫy hay gặp
- Cấp chỗ bằng bộ đếm `next_slot++` (không bao giờ dùng lại số cũ), hoặc cấp chỗ trống **cuối cùng** thay vì **nhỏ nhất**.
- Quên trả chỗ khi client **đóng đột ngột** (`recv` trả `0` hay `-1`), chỉ trả khi nhận `QUIT`.
- Quên `close()` kết nối bị `FULL` và kết nối của client đã rời.
- Chỗ của client này bị ghi đè sang client khác khi mảng được tái sử dụng (nhớ đặt lại bộ đệm dòng của ô khi cấp chỗ).

## Gợi ý
- Giữ mảng `slot_fd[N]` (`-1` = trống). Cấp chỗ: duyệt `i = 0..N-1`, lấy `i` đầu tiên có `slot_fd[i] < 0`, số chỗ là `i + 1`.
- Với `select`: mảng đó cũng chính là danh sách client để dựng `fd_set` mỗi vòng. `WHO` trả `i + 1`; `LIST` duyệt mảng theo thứ tự `i` nên tự tăng dần.
