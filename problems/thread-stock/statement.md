# Kho vé dùng chung, bán không quá số vé

Viết server chạy bằng `./server <cổng> <S>` (`0 ≤ S ≤ 100000`). Server giữ **một kho `S` vé duy nhất dùng chung cho mọi client**
(biến toàn cục, mất khi server khởi động lại). Mỗi client được phục vụ trong **một luồng riêng**
(`pthread_create` + `pthread_detach`). **Không được dùng:** `fork`, `select`, `poll`, `epoll`.

## Giao thức (mỗi lệnh là một dòng, kết thúc bằng `\n`; bỏ `\r` cuối dòng nếu có)

| Client gửi | Server trả lời | Ý nghĩa |
|---|---|---|
| `BUY <k>` | `OK <còn>` nếu `kho ≥ k`: trừ `k` vé, `<còn>` là số vé **sau khi trừ**. Ngược lại `SOLDOUT` (kho giữ nguyên, **không bán một phần**). | Mua `k` vé |
| `LEFT` | `LEFT <còn>` | Số vé còn lại trong kho |
| `MINE` | `MINE <n>` | Tổng số vé **kết nối này** đã mua được (mỗi kết nối tính riêng, bắt đầu từ 0) |
| `QUIT` | `BYE`, rồi server đóng kết nối | Thoát |
| Mọi dòng khác | `ERR` (giữ kết nối) | Lệnh sai |

- `<k>` gồm **1 đến 4 chữ số thập phân** và giá trị `≥ 1`. `7`, `007`, `0001`, `9999` hợp lệ. `0`, `00`, `10000`, `-1`, `+5`,
  `5x`, `1.5`, `0x10`, rỗng đều là `ERR`.
- Mọi từ khóa **phân biệt hoa thường**, lệnh và tham số cách nhau **đúng một dấu cách**. Dòng rỗng, `buy 1`, `BUY  1`, `BUY 1 `, `LEFT `, `QUIT now` đều là `ERR`.
- **Giả lập hỏi cơ sở dữ liệu:** trong lệnh `BUY`, giữa bước *kiểm tra còn đủ vé* và bước *trừ kho*, gọi `usleep(1000)` (1 ms).
  Server thật cũng có khoảng hở như vậy (đọc kho, tính tiền, ghi sổ…). Đây là chỗ hai luồng chen nhau.
- Một lệnh không có `\n` (client đóng giữa chừng) bị bỏ qua. Mỗi dòng dài tối đa 200 byte (không tính `\n`).

## Bài này để làm gì
`thread-mutex-log` luyện "hai bước phải nằm trong một lần khóa" trên một mảng. Ở `thread-visit-counter`, mutex bảo vệ một **tệp**. Bài này là
tình huống thật của các đề *đặt hàng / đặt chỗ / mượn sách*: **kiểm tra điều kiện rồi mới sửa** trên dữ liệu chung, qua mạng:

| Kỹ thuật | Làm ở bài này |
|---|---|
| Check-then-act trong **một** vùng khóa: đọc `stock`, so với `k`, trừ, đọc lại `stock` để trả lời | Hàm `buy()` |
| Khóa chỉ quanh bước trừ (kiểm tra ngoài khóa) vẫn **bán lố vé** | 50 client cùng `BUY 1` khi chỉ còn 20 vé |
| Biến dùng **riêng** cho từng client là biến cục bộ của hàm luồng, không phải biến toàn cục | `MINE` |
| Một client chậm / im lặng **không được giữ khóa** làm kẹt người khác | Khóa chỉ trong `buy()` và đọc `stock`, không bao quanh `recv`/`send` |
| Ghép dòng từ `recv`, `malloc` đối số luồng, đóng `fd` | Như `thread-echo` |

## Ràng buộc và bộ chấm kiểm tra
- Các lệnh có thể đến từng byte, hoặc hàng chục lệnh dính nhau trong một lần gửi. Gặp `QUIT` giữa một khối lệnh dính nhau thì trả lời các
  lệnh đứng trước, trả `BYE`, đóng và **bỏ** các lệnh đứng sau.
- Khi nhiều client cùng `BUY`: tổng `k` của mọi lệnh `OK` **không bao giờ vượt `S`**, mỗi số `<còn>` trả về của các lệnh `OK` là **khác nhau**,
  và với từng client thì dãy `<còn>` giảm dần. Sau khi mọi lệnh kết thúc, `S - (tổng k đã bán)` đúng bằng `LEFT`.
- Tới 50 client cùng lúc (bộ chấm gửi lệnh của tất cả client gần như đồng thời).
- Client đóng đột ngột (RST), hay `shutdown` chiều gửi sau khi gửi lệnh (vẫn phải trả lời hết rồi mới đóng), không làm server thoát.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 phiên liên tiếp (6 đợt × 50 client).
- Không in gì ra stdout.

## Ví dụ

```
./server 9000 3

client A                    client B
BUY 2    → OK 1             LEFT     → LEFT 1
BUY 2    → SOLDOUT          BUY 1    → OK 0
MINE     → MINE 2           MINE     → MINE 1
QUIT     → BYE              BUY 1    → SOLDOUT
```

## Bẫy hay gặp
- **Kiểm tra ngoài khóa, trừ trong khóa:** `if (stock >= k) { lock; stock -= k; unlock; }`. 50 luồng cùng thấy `stock = 20 ≥ 1` rồi cùng trừ: kho âm, bán lố.
  Khóa phải bao **cả hai bước**.
- **Trả lời bằng số đọc sau khi mở khóa:** `unlock; sprintf("OK %d", stock)` có thể in số của người khác. Đọc `stock` **trong** vùng khóa vào biến cục bộ.
- **Giữ khóa lúc `send`/`recv`:** client không đọc phản hồi làm cả server đứng. Cách đúng: tính xong trong vùng khóa, mở khóa, rồi mới `send`.
- **`mine` khai báo toàn cục:** mọi client dùng chung một số `MINE`. Biến này thuộc về **hàm luồng**.
- **Bán một phần:** `BUY 5` khi còn 3 vé không được bán 3 vé rồi báo `SOLDOUT`.
- **Dùng `atoi` để kiểm tra `<k>`:** `atoi("5x") = 5`, `atoi("-3") = -3`. Duyệt từng ký tự `'0'..'9'`.

## Gợi ý
- `int stock; pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;` đều toàn cục.
- Mẫu cho `buy()`: `lock; if (stock >= k) { usleep(1000); stock -= k; ok = 1; } left = stock; unlock;` rồi mới `send`.
- `usleep` cần `#include <unistd.h>`. Nó chỉ ngủ luồng đang gọi, các luồng khác (không cần khóa) vẫn chạy. Vì `usleep(1000)` nằm **trong** vùng khóa, 20 lệnh `BUY`
  thành công mất khoảng 20 ms: bình thường.
- Mẫu ghép dòng, `malloc` đối số luồng: xem `thread-echo` và `thread-max-n`.
- Bài cặp phía client: `stock-buyer` (client tự mua vé tới khi `SOLDOUT`, dùng đúng giao thức này). Chạy nó với server của bạn để thử.
