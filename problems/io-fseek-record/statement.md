# Truy cập ngẫu nhiên bản ghi bằng fseek và ftell

```c
int  fseek(FILE *fp, long offset, int whence);   // 0 là thành công; whence: SEEK_SET (từ đầu), SEEK_CUR, SEEK_END (từ cuối)
long ftell(FILE *fp);                            // vị trí hiện tại, tính bằng byte từ đầu tệp; -1 nếu lỗi
```

- Kích thước tệp: `fseek(f, 0, SEEK_END); long size = ftell(f);`.
- Bản ghi thứ `idx` (đếm từ 0) nằm ở byte `idx * sizeof(Rec)`, **không phải** `idx`.
- Chế độ mở: `"rb"` chỉ đọc; **`"r+b"` đọc và ghi, không xoá nội dung, tệp phải đã tồn tại**; `"wb"`/`"w+b"` **xoá sạch tệp**;
  `"ab"`/`"a+b"` **luôn ghi vào cuối tệp, bỏ qua `fseek`**.
- Trên cùng một `FILE *` mở đọc/ghi, giữa một lần đọc và một lần ghi phải gọi `fseek` (hoặc `fflush`).

## Đề bài

Có sẵn tệp tiêu đề `rec.h`:

```c
#include "rec.h"
typedef struct { int id; char name[24]; double balance; } Rec;   // sizeof(Rec) == 40
```

Tệp `path` là một mảng bản ghi `Rec` (ảnh nhị phân, như bài `io-struct-bin`). Viết ba hàm (không viết `main`):

```c
int rec_count(const char *path);
int rec_get(const char *path, int idx, Rec *out);
int rec_put(const char *path, int idx, const Rec *r);
```

- `rec_count`: số bản ghi **đủ** trong tệp (`kích thước / sizeof(Rec)`, bỏ phần dư), dùng `fseek` + `ftell` để lấy kích thước. Không mở được: `-1`.
- `rec_get`: đọc bản ghi `idx` vào `*out`, trả `0`. `idx < 0`, `idx >= rec_count` hoặc không mở được tệp: trả `-1`.
- `rec_put`: **ghi đè đúng bản ghi `idx`** tại chỗ (các bản ghi khác và độ dài tệp không đổi), trả `0`. Với `idx == rec_count` thì **nối thêm** một bản ghi
  vào cuối. `idx < 0`, `idx > rec_count` hoặc tệp không tồn tại: trả `-1` (không tạo tệp).

## Ví dụ

Tệp 3 bản ghi: `rec_put("f", 1, &r)` đổi bản ghi giữa, tệp vẫn dài 120 byte; `rec_put("f", 3, &r)` nối bản ghi mới (dài 160 byte); `rec_put("f", 5, &r)` trả `-1`.

## Ràng buộc và bộ chấm kiểm tra
- Tệp từ 0 đến 5000 bản ghi (có thể kết thúc dở giữa một bản ghi): hàm phải truy cập thẳng, không đọc từ đầu.
- Bộ chấm kiểm tra tệp sau mỗi `rec_put` (mọi byte) và gọi từng hàm hàng trăm lần liên tiếp: quên `fclose` sẽ bị bắt.
- `"wb"`/`"w+b"` xoá tệp, `"ab"` ghi nhầm vào cuối, nhân thiếu `sizeof(Rec)`, kiểm tra biên lệch 1 đều bị bắt riêng.

## Kiến thức nền
Mẫu "tệp bản ghi độ dài cố định + `fseek`" cho phép đọc/ghi một bản ghi ở bất kỳ vị trí nào trong thời gian không đổi: cách hoạt động của cơ sở dữ liệu đơn giản.
