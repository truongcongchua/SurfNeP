# Đọc đủ n byte bằng read (readn)

```c
ssize_t read(int fd, void *buf, size_t n);
```

`read` (và `recv` trên socket) **không hứa đọc đủ `n` byte**: nó trả về ngay những byte đang có, có thể ít hơn `n` rất nhiều
(dữ liệu đến thành từng mảnh). Giá trị trả về: `> 0` số byte đọc được; `0` **hết dữ liệu** (đầu ghi đã đóng); `-1` lỗi.

Mọi giao thức có "độ dài tiền tố" hay "khối n byte" (`length-prefix`, `sv-struct`, `tcp-put-get`) cần một hàm đọc **đúng n byte**.

## Đề bài

Viết hàm (không viết `main`):

```c
ssize_t readn(int fd, void *buf, size_t n);
```

Đọc từ `fd` vào `buf` cho đến khi đủ `n` byte:

- gọi `read` lặp lại, mỗi lần đọc **tiếp ở vị trí `buf + đã_đọc`** với **`n - đã_đọc`** byte còn lại;
- đủ `n` byte thì trả `n`;
- gặp hết dữ liệu (`read` trả `0`) trước khi đủ thì **dừng và trả số byte đã đọc được** (có thể là `0`), không phải `-1`;
- `read` trả `-1` thì trả `-1`;
- `n == 0` trả `0`, không đọc gì.

Bộ chấm tạo một đường ống (pipe), một tiến trình khác ghi dữ liệu vào đó thành các mảnh có kích thước và độ trễ khác nhau
(1 byte, hàng chục byte, cả khối), rồi gọi `readn` lần lượt với một dãy kích thước. Mỗi lần gọi in `want`, `got`, mã băm và vài byte đầu
của dữ liệu nhận được; cuối cùng thử đọc thêm 1 byte để kiểm tra rằng `readn` không nuốt hay bỏ sót dữ liệu.

## Ví dụ

Đầu ghi gửi `abc` rồi `defgh` rồi đóng. Gọi `readn(fd, buf, 4)` trả `4` (`abcd`); gọi tiếp `readn(fd, buf, 10)` chỉ có `efgh` nên trả `4`; gọi tiếp trả `0`.

## Ràng buộc và bộ chấm kiểm tra
- `n` từ 0 đến 70000; tổng dữ liệu tới 200 KB; dữ liệu chứa mọi giá trị byte (kể cả `0x00`).
- Mảnh ghi 1 byte với độ trễ nhỏ: một lần `read` đơn lẻ sẽ sai. `buf` có vùng canary phía sau `n` byte: ghi quá `n` bị phát hiện.
- Hết dữ liệu giữa chừng: phải trả số byte đã có; lặp vô hạn khi `read` trả `0` sẽ bị tính là quá thời gian.

## Kiến thức nền
Hai lỗi kinh điển: quên dịch con trỏ (`buf + got`) làm các lần đọc ghi đè nhau, và quên giảm `n - got` làm đọc lấn sang dữ liệu của thông điệp kế tiếp.
