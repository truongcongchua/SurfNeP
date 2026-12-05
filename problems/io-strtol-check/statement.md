# Đổi chuỗi sang số có kiểm tra bằng strtol

```c
int  atoi(const char *s);
long strtol(const char *s, char **end, int base);
```

- `atoi` **không báo lỗi**: `atoi("abc")` và `atoi("0")` đều trả `0`; `atoi("12abc")` trả `12`.
- `strtol(s, &end, 10)` trả giá trị đọc được và đặt `end` trỏ tới **ký tự đầu tiên không dùng**:
  - `end == s`: không đọc được chữ số nào;
  - `*end != '\0'`: còn ký tự thừa sau số.
- `strtol` bỏ qua khoảng trắng đầu (`' '`, `'\t'`...) và nhận dấu `+`/`-`. Trên máy 64 bit, `long` rộng hơn `int`
  nên kết quả có thể lớn hơn `INT_MAX` (cần so sánh với `INT_MIN`/`INT_MAX` trong `<limits.h>`).
  Số quá lớn so với `long` thì kết quả bị chặn ở `LONG_MAX`/`LONG_MIN`.

## Đề bài

Mỗi dòng `stdin` (sau khi bỏ `\r\n`) là **một token**, toàn bộ dòng. In đúng một dòng cho mỗi token:

- `INT <giá trị>` nếu token là **số nguyên thập phân hợp lệ**: dấu `+` hoặc `-` tuỳ chọn, rồi **ít nhất một chữ số**, không còn
  ký tự nào khác (kể cả khoảng trắng đầu hoặc cuối), và giá trị nằm trong `[-2147483648, 2147483647]`;
- `BAD` trong mọi trường hợp còn lại, kể cả dòng rỗng.

## Ví dụ

Đầu vào:
```
42
-17
12abc
 5
+007
2147483648
abc
```
Đầu ra:
```
INT 42
INT -17
BAD
BAD
INT 7
BAD
BAD
```

## Ràng buộc và bộ chấm kiểm tra
- Mỗi token dài tối đa 200 ký tự; dòng cuối có thể không có `\n`; có thể có `\r\n`.
- Số có thể có rất nhiều số 0 đứng đầu (ví dụ 100 chữ số 0 rồi `5` vẫn là `INT 5`), hoặc có 100 chữ số khác 0 (quá lớn, `BAD`).
- Không xét hệ cơ số khác 10: `0x1F`, `0b11`, `1e3`, `1_000` đều là `BAD`.
- Không cần dùng `errno`.

## Kiến thức nền
Điều kiện hợp lệ của `strtol`: `end != s && *end == '\0'`. Ngoài ra phải tự kiểm tra ký tự đầu không phải khoảng trắng,
vì `strtol` lặng lẽ bỏ qua nó.
