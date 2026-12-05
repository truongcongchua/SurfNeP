# Chép tệp văn bản và đổi sang chữ hoa (fopen/fclose)

```c
FILE *fopen(const char *path, const char *mode);   // "r" đọc, "w" ghi (xoá nội dung cũ), "a" ghi nối; lỗi: NULL
int   fclose(FILE *fp);                            // đóng và đẩy dữ liệu còn trong bộ đệm; 0 là thành công
char *fgets(char *buf, int size, FILE *fp);        // NULL khi hết tệp
int   fputs(const char *s, FILE *fp);
```

Dữ liệu ghi bằng `fputs`/`fprintf` nằm trong **bộ đệm của thư viện** cho tới khi `fclose` (hoặc `fflush`, hoặc chương trình
kết thúc). Quên `fclose` thì tệp trên đĩa thiếu dữ liệu và còn bị rò rỉ `FILE *` cùng file descriptor.

## Đề bài

Viết hàm (không viết `main`):

```c
int copy_upper(const char *src, const char *dst);
```

Hàm chép tệp văn bản `src` sang `dst`, đổi mọi chữ cái `a`–`z` thành `A`–`Z` (các ký tự khác giữ nguyên) và trả về
**số dòng** của `src`:

- số dòng = số byte `'\n'`, cộng thêm 1 nếu tệp không rỗng mà **byte cuối không phải `'\n'`**;
- `dst` được tạo mới, nếu đã tồn tại thì **bị thay hoàn toàn** (nội dung cũ mất);
- không mở được `src` (không tồn tại, v.v.): trả về `-1` và **không được tạo `dst`**;
- mở được `src` nhưng không tạo được `dst` (ví dụ nằm trong thư mục không tồn tại): trả về `-1`, và phải đóng `src`.

Bộ chấm gọi hàm rồi **đọc ngay** `dst` bằng chương trình riêng; sau đó gọi hàm hàng trăm lần liên tiếp.

## Ví dụ

`a.txt` chứa `Hello\nworld 42` (dòng cuối không có `\n`). Gọi `copy_upper("a.txt", "b.txt")` trả về `2`; `b.txt` chứa
`HELLO\nWORLD 42`.

## Ràng buộc và bộ chấm kiểm tra
- Tệp là văn bản (không có byte `0x00`); một dòng có thể dài hơn 10000 ký tự, tệp tới vài trăm KB; byte `>= 0x80` giữ nguyên.
- Quên `fclose` sẽ bị bắt ở hai chỗ: dữ liệu chưa được đẩy ra tệp lúc bộ chấm đọc, và sau khoảng 250 lần gọi hết file descriptor
  (bài nộp chạy với giới hạn 256 fd), kể cả ở nhánh lỗi.
- Đếm dòng bằng số lần `fgets` trả về sẽ sai khi dòng dài hơn bộ đệm của bạn.

## Kiến thức nền
Mỗi lần `fopen` thành công phải có đúng một `fclose`, ở **mọi** đường thoát khỏi hàm (kể cả `return -1` giữa chừng).
