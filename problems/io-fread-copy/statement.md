# Chép tệp nhị phân theo khối (fread, fwrite)

```c
size_t fread (void *ptr, size_t size, size_t nmemb, FILE *fp);
size_t fwrite(const void *ptr, size_t size, size_t nmemb, FILE *fp);
```

- Cả hai trả về **số phần tử** (`nmemb`) đã xử lý, **không phải số byte**.
- `fread(buf, 1, n, fp)` (mỗi phần tử 1 byte) trả về đúng số byte đọc được. Trả về nhỏ hơn `n` nghĩa là hết tệp hoặc lỗi (phân biệt
  bằng `feof(fp)` / `ferror(fp)`); trả `0` ở lần đọc cuối cùng.
- `fread(buf, n, 1, fp)` chỉ trả `1` nếu đọc **đủ cả n byte**, ngược lại là `0` và phần đọc dở vẫn nằm trong `buf` mà bạn không biết có bao nhiêu byte.
- `fgets`/`strlen`/`fputs` dừng ở byte `0x00` nên **không dùng được** cho dữ liệu nhị phân. Mở tệp nhị phân bằng `"rb"`/`"wb"`.

## Đề bài

Viết hàm (không viết `main`):

```c
long copy_file(const char *src, const char *dst);
```

Chép nguyên vẹn `src` sang `dst` **từng byte một** (tệp nhị phân bất kỳ) và trả về **số byte đã chép**.

- `dst` được tạo mới hoặc **thay hoàn toàn** nếu đã có (kể cả khi `dst` cũ dài hơn).
- Không mở được `src`: trả `-1`, **không tạo** `dst`.
- Mở được `src` nhưng không tạo được `dst` (thư mục không tồn tại): trả `-1` và phải đóng `src`.
- Dùng bộ đệm cỡ cố định (ví dụ 4096 byte); tệp có thể lớn hơn bộ đệm rất nhiều.

## Ví dụ

`a.bin` gồm 5 byte `00 01 ff 00 0a` -> `copy_file("a.bin", "b.bin")` trả `5` và `b.bin` có đúng 5 byte đó.

## Ràng buộc và bộ chấm kiểm tra
- Kích thước từ 0 đến vài MB, kể cả đúng bằng 1, 255, 256, 4095, 4096, 4097, 8192 và 65536 byte. Dữ liệu chứa mọi giá trị byte.
- Bộ chấm so sánh kích thước và mã băm của `dst` ngay sau khi hàm trả về, rồi gọi hàm hàng trăm lần liên tiếp (rò `FILE *` sẽ bị bắt).
- Khối cuối cùng thường **ngắn hơn** bộ đệm: ghi `sizeof buf` byte thay vì số byte đã đọc làm `dst` dài hơn `src`.

## Kiến thức nền
Mẫu chuẩn: `while ((n = fread(buf, 1, sizeof buf, in)) > 0) fwrite(buf, 1, n, out);`. Dùng `n` (số vừa đọc), không dùng `sizeof buf`.
