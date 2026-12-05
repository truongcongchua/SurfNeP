# Chép tệp bằng open, read, write (file descriptor)

```c
#include <fcntl.h>
#include <unistd.h>

int     open(const char *path, int flags, mode_t mode);   // trả fd >= 0, hoặc -1 khi lỗi
ssize_t read (int fd, void *buf, size_t n);               // số byte đọc được; 0 = hết tệp; -1 = lỗi
ssize_t write(int fd, const void *buf, size_t n);         // số byte đã ghi (có thể ÍT HƠN n); -1 = lỗi
int     close(int fd);
```

- Cờ mở: `O_RDONLY`, `O_WRONLY`, `O_RDWR`, kết hợp `O_CREAT` (tạo nếu chưa có), `O_TRUNC` (cắt về 0 byte),
  `O_APPEND` (mọi lần ghi vào cuối), `O_EXCL` (với `O_CREAT`: lỗi nếu đã tồn tại).
- Khi dùng `O_CREAT` **bắt buộc truyền `mode`** (ví dụ `0644`); quên thì quyền của tệp mới là giá trị rác.
- `read`/`write` **không có bộ đệm** như `FILE *`: ghi xong là dữ liệu đã nằm trong tệp. Nhưng `read` không tự thêm `'\0'`
  và chỉ nên dùng đúng số byte mà nó vừa trả về.
- Trên socket, `pipe`... `write` có thể ghi thiếu, nên chuẩn là viết vòng lặp ghi tới khi đủ.

## Đề bài

Viết hàm (không viết `main`):

```c
long fd_copy(const char *src, const char *dst);
```

Chép nguyên vẹn `src` sang `dst` chỉ bằng `open`/`read`/`write`/`close`, trả về **số byte đã chép**.

- `dst` mở bằng `O_WRONLY | O_CREAT | O_TRUNC` với quyền `0644`: tạo mới hoặc **thay hoàn toàn** nội dung cũ.
- Không mở được `src`: trả `-1`, **không tạo** `dst`.
- Mở được `src` nhưng không mở được `dst`: trả `-1` và phải `close(src)`.
- Bộ đệm cỡ cố định (ví dụ 4096 byte); tệp có thể lớn hơn nhiều; dữ liệu nhị phân bất kỳ (có byte `0x00`).

## Ví dụ

`a.bin` có 5 byte `00 01 ff 00 0a`: `fd_copy("a.bin", "b.bin")` trả `5`; `b.bin` mới có quyền `644`.

## Ràng buộc và bộ chấm kiểm tra
- Kích thước từ 0 đến vài MB (kể cả đúng bằng 4095, 4096, 4097 byte). Bộ chấm kiểm tra nội dung, quyền (`MODE`) và gọi hàm hàng trăm lần:
  quên `close` sẽ hết file descriptor (giới hạn 256).
- `dst` cũ dài hơn `src`: thiếu `O_TRUNC` sẽ còn dữ liệu thừa. Có `O_APPEND` hoặc `O_EXCL` đều sai.
- `write(out, buf, sizeof buf)` thay vì số byte `read` vừa trả về làm `dst` dài hơn `src`.

## Kiến thức nền
Giá trị trả về của `read`: `> 0` còn dữ liệu, `0` hết tệp, `< 0` lỗi. Vòng lặp chuẩn: `while ((n = read(in, buf, sizeof buf)) > 0) { ... write(out, buf, n) ... }`.
Đây cũng là cách đọc từ socket: `recv` trả `0` khi đối phương đóng kết nối.
