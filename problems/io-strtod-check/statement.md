# Đổi chuỗi sang số thực có kiểm tra bằng strtod

```c
double atof  (const char *s);
double strtod(const char *s, char **end);               // chỉ 2 tham số: KHÔNG có base như strtol
float  strtof(const char *s, char **end);
long double strtold(const char *s, char **end);
```

- `atof` **không báo lỗi**: `atof("abc")` và `atof("0")` đều trả `0.0`; `atof("1.5xyz")` trả `1.5`.
- `strtod(s, &end)` giống `strtol` ở chỗ `end` trỏ tới ký tự đầu tiên không dùng: `end == s` là không đọc được gì, `*end != '\0'` là còn ký tự thừa.
- Khác `strtol`, `strtod` nhận **rất nhiều** dạng, nhiều dạng bạn không ngờ tới:
  - bỏ qua khoảng trắng đầu; nhận `+`/`-`;
  - `"1."`, `".5"`, `"1e3"`, `"1E-3"`;
  - số hex `"0x1F"`, `"0x1p3"`;
  - `"inf"`, `"infinity"`, `"nan"` (không phân biệt hoa thường).
- Số quá lớn: trả `HUGE_VAL` (vô cực) và đặt `errno = ERANGE`. Số quá nhỏ (gần 0 hơn số nhỏ nhất biểu diễn được): trả `0` hoặc số phi chuẩn và **cũng** đặt `errno = ERANGE`.
  Nên `errno == ERANGE` không cho biết là tràn trên hay tràn dưới.
- `errno` không được `strtod` xoá về 0 khi thành công: phải tự gán `errno = 0` trước khi gọi nếu muốn kiểm tra nó.

## Đề bài

Mỗi dòng `stdin` (sau khi bỏ `\r\n`) là **một token**, toàn bộ dòng. In đúng một dòng cho mỗi token:

- `NUM <giá trị>` nếu token là **số thực thập phân hợp lệ**, in giá trị bằng `printf("%.6g")`;
- `BAD` trong mọi trường hợp còn lại, kể cả dòng rỗng.

Token hợp lệ khi thoả **tất cả**:

1. Có dạng: dấu `+` hoặc `-` tuỳ chọn, rồi phần định trị là `chữ số`, `chữ số.`, `chữ số.chữ số` hay `.chữ số` (**ít nhất một chữ số**), rồi phần mũ tuỳ chọn gồm `e` hoặc `E`, dấu tuỳ chọn, **ít nhất một chữ số**.
2. Không có ký tự nào khác, kể cả khoảng trắng đầu hoặc cuối. Cho nên `0x10`, `inf`, `nan`, `1e` và `1e+` đều là `BAD`.
3. Giá trị không bị **tràn trên** (không thành vô cực). Tràn dưới thì vẫn hợp lệ: `1e-400` là `NUM 0`.

## Ví dụ

Đầu vào:
```
3.14
-0.5
1e3
.5
1.
 2.5
0x10
inf
1e400
1e-400
abc
```
Đầu ra:
```
NUM 3.14
NUM -0.5
NUM 1000
NUM 0.5
NUM 1
BAD
BAD
BAD
BAD
NUM 0
BAD
```

## Ràng buộc và bộ chấm kiểm tra
- Mỗi token dài tối đa 200 ký tự; dòng cuối có thể không có `\n`; có thể có `\r\n`.
- Có test: `-0` (in `NUM -0`), `1.7976931348623157e308` (số lớn nhất, hợp lệ), `1.8e308` (tràn), `1e-330` (tràn dưới, `NUM 0`), `4.9e-324`, phần định trị 199 chữ số, hex, `inf`, `nan`, `Infinity`, khoảng trắng đầu, cuối.
- Không dùng `atof` (không phân biệt được `abc` với `0`). Không cần dùng `errno` để giải: tràn trên so với `DBL_MAX` trong `<float.h>`.

## Kiến thức nền
Điều kiện hợp lệ cơ bản: `end != s && *end == '\0'`. Nhưng vì `strtod` nhận quá nhiều dạng, bạn phải **tự giới hạn** tập ký tự cho phép (ví dụ `strspn(s, "0123456789+-.eE") == strlen(s)`) trước khi gọi nó.
`NaN` so sánh với mọi số đều sai, nên `v > DBL_MAX` không bắt được `nan`: ngăn nó từ tập ký tự.
