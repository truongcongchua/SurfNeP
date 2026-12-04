# Máy cộng dồn dùng fork

Viết `./server <cổng>` phục vụ mỗi client bằng **một tiến trình con** (`fork`). **Không được dùng:** `select`, `poll`, `epoll`, `pthread`.

## Giao thức (mỗi lệnh là một dòng, kết thúc bằng `\n`; bỏ `\r` cuối dòng nếu có)

Mỗi client có **một tổng `sum` và một bộ đếm `cnt` riêng của nó**, cùng bắt đầu từ 0 khi kết nối. Client này cộng
không ảnh hưởng gì tới client kia.

| Lệnh từ client | Phản hồi của server |
|---|---|
| (vừa kết nối) | `READY` |
| `ADD <n>` | `OK <sum mới>`; `sum += n`, `cnt += 1` |
| `SUM` | `SUM <sum>` |
| `COUNT` | `COUNT <cnt>` (số lần `ADD` thành công) |
| `RESET` | `OK 0`; đặt cả `sum` lẫn `cnt` về 0 |
| `QUIT` | `BYE` rồi đóng kết nối |
| bất cứ thứ gì khác | `ERR` (kết nối vẫn mở, trạng thái không đổi) |

Mỗi phản hồi là một dòng kết thúc bằng `\n`.

## Ràng buộc
- `<n>` gồm dấu `-` tùy chọn rồi **1 đến 10 chữ số thập phân**, và `|n| ≤ 10^9`. `007`, `-0`, `0000000007` hợp lệ
  (cộng 7, 0, 7). `+5`, `1.5`, `1e3`, `0x10`, `1000000001`, `12345678901`, `-` là `ERR`. `ADD` sai thì `sum`, `cnt` giữ nguyên.
- Mọi từ khóa **phân biệt hoa thường**, lệnh và tham số cách nhau **đúng một dấu cách**. Dòng rỗng, `add 5`, `SUM `, `QUIT now`,
  `COUNT 1` đều là `ERR`.
- `sum` có thể rất lớn (3000 lần `ADD 1000000000` → `3000000000000`): dùng `long long`.
- Mỗi dòng dài tối đa 200 byte (không tính `\n`). Dòng dài hơn tối đa đó không bao giờ là lệnh hợp lệ; tối đa 60 client cùng lúc.
- TCP là luồng byte: một lệnh có thể đến từng byte một, hoặc hàng chục lệnh dính nhau trong một lần gửi. Gặp `QUIT` giữa
  một khối lệnh dính nhau thì trả lời các lệnh đứng trước, trả `BYE`, đóng, **bỏ** các lệnh đứng sau.
- Client đóng chiều gửi (`shutdown(SHUT_WR)`) sau khi gửi lệnh: vẫn phải trả lời đủ các lệnh đã nhận rồi mới đóng.
- Client đóng đột ngột (kể cả `RST`) không được làm server thoát; một client không đọc phản hồi không được làm kẹt client khác.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm chạy 300 phiên liên tiếp.
- Không in gì ra stdout.

## Ví dụ

```
(client A kết nối)    ← READY
(client B kết nối)    ← READY
A → ADD 10            A ← OK 10
B → ADD 1             B ← OK 1
A → ADD -3            A ← OK 7
B → SUM               B ← SUM 1          (không phải 8)
A → COUNT             A ← COUNT 2
A → QUIT              A ← BYE   (rồi bị đóng)
```


## Cái bẫy riêng của `fork`
1. **Zombie**: cha phải `waitpid` các con đã kết thúc (`signal(SIGCHLD, handler)`, handler gọi `waitpid(-1, NULL, WNOHANG)` **trong vòng `while`**
   vì nhiều `SIGCHLD` có thể bị gộp làm một). Bộ chấm đếm zombie sau khi 20 rồi 30 client rời đi.
2. **Cha giữ fd của client**: sau `fork`, cha phải `close(fd)` của client. Nếu không, khi con `close`, socket vẫn còn một tham chiếu
   ở cha nên client **không bao giờ thấy kết nối đóng** (và cha rò rỉ fd, hết 256 sau 256 client).
3. **Cha chờ con**: đừng `wait()` ngay sau `fork` trong cha, nếu không cha phải chờ client này xong mới `accept` được client kế tiếp.

Điểm dễ chịu: `sum`, `cnt`, bộ đệm là **biến cục bộ của tiến trình con**, mỗi con một bản riêng, không cần mảng như `select`.

## Một giao thức, ba kiến trúc
Cùng giao thức này được giao ở ba bài: `acc-select`, `acc-fork`, `acc-thread`. Làm cả ba rồi so sánh:

| | `select` (1 tiến trình, 1 luồng) | `fork` (1 tiến trình / client) | `pthread` (1 luồng / client) |
|---|---|---|---|
| `sum`, `cnt`, bộ đệm dòng của client nằm ở | **mảng/struct do bạn tự quản** (`clients[i]`) | biến cục bộ của tiến trình con | biến cục bộ của hàm luồng |
| Khi client rời đi | phải **reset ô** (`sum=0`, `cnt=0`, `len=0`) trước khi dùng lại | tiến trình con thoát, hệ điều hành dọn | luồng kết thúc, ngăn xếp của nó biến mất |
| Việc phải nhớ | dựng lại `fd_set` mỗi vòng, `max_fd`, bộ đệm riêng | `close` đúng phía, `waitpid` trong handler `SIGCHLD` | `malloc` đối số cho luồng, `pthread_detach`, luồng tự `close` |
| Lỗi kinh điển | quên reset ô → client mới thừa hưởng tổng của người cũ | zombie; cha giữ fd nên client không thấy kết nối đóng | truyền `&fd` của biến vòng lặp |
| Chia sẻ dữ liệu giữa các client | dễ (cùng bộ nhớ) | khó (khác tiến trình, cần IPC) | dễ nhưng **phải khóa** (`mutex`) |

(Giao thức này cố ý **không** có trạng thái dùng chung giữa các client, nên cả ba kiến trúc đều làm được mà không cần khóa.)

## Gợi ý
- Tách một hàm xử lý **một dòng** (nhận con trỏ tới `sum`, `cnt` của client đó, trả về "có phải QUIT không") rồi dùng lại
  cho mọi kiến trúc. Phân tích `<n>` bằng vòng `for` kiểm tra từng ký tự, đừng dùng `atoi` để kiểm tra hợp lệ.
- Tách dòng bằng bộ đệm riêng: `recv` vào `buf + len`, lặp `strchr(start, '\n')`, phần dở dang `memmove` về đầu bộ đệm.
- `READY\n` gửi **ngay sau khi nhận kết nối**, trước khi client gửi gì.
