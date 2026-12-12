# Dự án: `codec.c` — tách, thoát và ghép trường

Đây là tầng thấp nhất của project đặt vé máy bay (`common/codec.c`). Mọi dòng giao thức có dạng

```
LOGIN|7|hien01|mat%7Ckhau
```

các **trường ngăn nhau bằng `|`**. Muốn đưa `|`, `%` hay xuống dòng vào *nội dung* một trường thì phải **thoát** thành `%XX`
(`XX` là mã byte, hai chữ số hex). Bộ chấm đưa sẵn **đúng các tệp `.h` của project** (`codec.h`, `status.h`, `size_limits.h`);
bạn viết `codec.c`. Làm xong có thể chép thẳng vào project.

```c
status_t codec_split(char *line, char *fields[], size_t max_fields, size_t *field_count);
status_t codec_escape(const char *field, char *out, size_t out_size);
status_t codec_join(const char *const fields[], size_t field_count, char *out, size_t out_size, size_t *out_len);
```

Không viết `main`. Được dùng `<string.h>`, `<stdio.h>`, `<ctype.h>`, `<stdlib.h>`.

## `codec_split`

Cắt `line` (chuỗi C, **không có LF**) thành các trường, **sửa ngay trên `line`**: `fields[i]` trỏ vào bên trong `line`,
mỗi trường là một chuỗi C đã giải mã.

- Trường ngăn nhau bởi `|`. Dòng rỗng có **một** trường rỗng; `a|` có hai trường (`a` và rỗng); `||` có ba.
- **Cắt trước, giải mã sau**: `a%7Cb` là *một* trường `a|b`, không phải hai.
- Giải mã `%XX` (hex hoa hoặc thường). Chỉ giải mã **một lần**: `%2541` thành `%41`, không thành `A`.
- `%` không theo sau bởi đúng hai chữ số hex (`%`, `%4`, `%4G`, `a%`) thì trả `STATUS_BAD_SYNTAX` (300).
- `%00` cũng trả `STATUS_BAD_SYNTAX`: byte `0` sẽ cắt cụt chuỗi C và giấu phần sau khỏi các hàm kiểm tra/ghi log.
- Nhiều hơn `max_fields` trường thì trả `STATUS_WRONG_FIELD_COUNT` (302). Duyệt từ trái sang phải, **lỗi gặp trước thì trả trước**:
  trường thứ 65 mà trường thứ 2 đã hỏng `%` thì kết quả là 300; trường thứ 65 hỏng mà vẫn đúng 65 trường thì là 302 (vì phát hiện
  "quá nhiều trường" xảy ra *trước khi* giải mã trường đó).
- Byte `>= 0x80` (UTF-8) giữ nguyên. Thành công: `*field_count` = số trường (luôn ≥ 1) và trả `STATUS_OK`. Khi lỗi không cần đặt `*field_count`.

## `codec_escape`

Chép `field` vào `out` (có `\0` cuối), thoát các byte **`%`, `|`, byte điều khiển `0x00–0x1F` và `0x7F`** thành `%XX`
với **hex in hoa** (`\n` → `%0A`, `|` → `%7C`, `%` → `%25`). Mọi byte khác (kể cả dấu cách và UTF-8) giữ nguyên.
Kết quả (cả `\0`) không vừa `out_size` byte thì trả `STATUS_TRUNCATED` (1002); `out_size == 0` cũng vậy. Không được ghi quá `out_size` byte.

## `codec_join`

Ghép `field_count` trường thành **một dòng**: mỗi trường qua `codec_escape`, nối bằng `|`, thêm **LF** cuối, rồi `\0`.
`*out_len` là độ dài dòng **tính cả LF**, không tính `\0`. `field_count == 0` cho dòng `"\n"`.

Một dòng giao thức tối đa **4096 byte tính cả LF** (`MAX_LINE_SIZE`). Nếu dòng không vừa trong 4096 byte, hoặc không vừa `out_size`
(cần cả chỗ cho `\0`), trả `STATUS_LINE_TOO_LONG` (303) — không ghi quá `out_size` byte. Ví dụ một trường `a` × 4095 ghép được
(4095 + LF = 4096), `a` × 4096 thì không, kể cả khi `out_size` là 8192.

## Bộ chấm kiểm tra

Harness đọc kịch bản `SPLIT`, `ESC`, `JOIN`, `ROUND` (ghép rồi tách lại và so với đầu vào), gọi hàm của bạn và in kết quả.
Các ca thử gồm trường rỗng, `%` hỏng, `%00`, giải mã hai lần, đúng 64 và 65 trường, `max_fields` nhỏ, mọi byte đặc biệt, kích thước
bộ đệm vừa khít và thiếu 1 byte, dòng đúng 4096 và 4097 byte, chuỗi ngẫu nhiên. Bộ đệm có vùng canary phía sau: ghi lấn bị phát hiện.

## Ví dụ

`SPLIT` với `a%7Cb|c%25d` cho hai trường `a|b` và `c%d`. `JOIN` các trường `a`, `b|c`, `%` cho dòng `a|b%7Cc|%25\n` (12 byte).

## Kiến thức nền

Tách trước rồi mới giải mã là điểm then chốt của mọi giao thức dạng dòng có ký tự thoát; giải mã trước thì dữ liệu người dùng
có thể giả dấu phân cách và đánh lừa server (tiêm trường). Từ chối `%00` chặn lỗi *null byte injection* (CWE-158).
