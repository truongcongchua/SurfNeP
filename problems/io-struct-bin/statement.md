# Lưu và nạp mảng struct dạng nhị phân

```c
size_t fwrite(const void *ptr, size_t size, size_t nmemb, FILE *fp);
size_t fread (void *ptr, size_t size, size_t nmemb, FILE *fp);
```

Với mảng cấu trúc, **`size` là kích thước một phần tử, `nmemb` là số phần tử**. Cả hai hàm trả về **số phần tử** hoàn chỉnh đã xử lý,
không phải số byte. Hai kiểu dùng sai phổ biến:

- `fread(a, n * sizeof(Rec), 1, fp)`: chỉ trả `1` khi đọc đủ **tất cả** `n` bản ghi, còn lại trả `0` dù đã đọc được nhiều bản ghi.
- `fwrite(a, n, sizeof(Rec), fp)`: ghi đúng dữ liệu nhưng giá trị trả về là `sizeof(Rec)` thay vì `n`, nên kiểm tra lỗi sai.

## Đề bài

Có sẵn tệp tiêu đề `rec.h`:

```c
#include "rec.h"
typedef struct { int id; char name[24]; double balance; } Rec;   // sizeof(Rec) == 40 (có 4 byte đệm)
```

Viết hai hàm (không viết `main`):

```c
int save_bin(const char *path, const Rec *a, int n);
int load_bin(const char *path, Rec *a, int max);
```

- `save_bin` ghi **ảnh bộ nhớ** của mảng (`n` phần tử, mỗi phần tử `sizeof(Rec)` byte, **một** lần gọi `fwrite`) vào `path` (tạo mới hoặc ghi đè),
  trả `n`; trả `-1` nếu không mở được tệp hoặc ghi không đủ `n` phần tử. `n` có thể bằng 0 (tệp rỗng).
- `load_bin` đọc tối đa `max` bản ghi **đầy đủ** từ `path` vào `a` bằng **một** lần gọi `fread`; trả số bản ghi đã đọc. Phần dư cuối tệp ngắn hơn
  `sizeof(Rec)` byte bị bỏ qua. Trả `-1` nếu không mở được tệp. `max` có thể bằng 0.

Mở tệp bằng chế độ nhị phân (`"wb"`, `"rb"`).

## Ví dụ

`save_bin("r.bin", {{1,"An",100.5},{2,"Binh",-3}}, 2)` trả `2`, tệp dài 80 byte. Tệp 100 byte (2 bản ghi và 20 byte dư) với `load_bin(.., max=10)` trả `2`.

## Ràng buộc và bộ chấm kiểm tra
- Tên tối đa 23 ký tự; `id` và `balance` là mọi giá trị hợp lệ (số âm, số thập phân).
- Tệp có thể rỗng, ngắn hơn một bản ghi, dài 40000 byte (1000 bản ghi) hoặc hơn nữa, hoặc kết thúc dở giữa một bản ghi.
- Mảng truyền vào `load_bin` chỉ có đúng `max` phần tử: ghi quá sẽ bị phát hiện.
- Bộ chấm kiểm tra từng byte của tệp (kể cả byte đệm, bộ chấm tự xoá về 0 trước khi gọi) và gọi hàng trăm lần liên tiếp: quên `fclose` sẽ bị bắt.

## Kiến thức nền
Ghi struct trực tiếp (`fwrite(&rec, sizeof rec, 1, f)`) là cách nhanh nhất lưu/đọc cơ sở dữ liệu nhỏ, nhưng tệp **chỉ đọc lại đúng trên máy cùng kiểu**
(kích thước `int`, thứ tự byte, padding). Chuyển qua mạng cần quy định byte order như bài `byte-order`.
