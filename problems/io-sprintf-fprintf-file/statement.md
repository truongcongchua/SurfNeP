# Ghi một bản ghi hai cách (fprintf và sprintf + fwrite)

Muốn ghi một dòng định dạng vào tệp có hai cách, và chúng **cho cùng một kết quả**:

```c
// Cách 1: một bước
int n = fprintf(fp, "%03d|%s\n", i, text);

// Cách 2: hai bước
char rec[96];
int n = sprintf(rec, "%03d|%s\n", i, text);   // dựng vào bộ nhớ, n = độ dài KHÔNG tính '\0'
fwrite(rec, 1, n, fp);                         // ghi đúng n byte (không phải sizeof rec, không phải n + 1)
```

Cách 2 là cách bạn sẽ dùng khi đích **không phải `FILE *`**, ví dụ `send(sock, rec, n, 0)` hay `write(fd, rec, n)`: lúc đó
phải biết chính xác độ dài, và `sprintf` trả về đúng con số đó.

Hai điều hay bị quên:

- **`fprintf` ghi vào bộ đệm của `FILE`, chưa phải vào tệp.** Dữ liệu chỉ chắc chắn nằm trong tệp sau `fclose` (hoặc `fflush`).
  Mở lại tệp để đọc khi chưa đóng thì thấy tệp rỗng hoặc thiếu. Còn `rec` của `sprintf` thì có hiệu lực ngay.
- **Không dùng dữ liệu người dùng làm chuỗi định dạng**: `fprintf(fp, text)` sai khi `text` chứa `%s`, `%d`, `%n`. Luôn viết `fprintf(fp, "%s", text)`.

## Đề bài

Mỗi dòng `stdin` là một đoạn văn bản tự do (có thể rỗng, có dấu cách, có `%`). Đánh số các dòng từ 1 (kể cả dòng rỗng).
Mở hai tệp trong thư mục hiện tại bằng `"w"`: `a.txt` và `b.txt`. Với dòng thứ `i` có nội dung `text` (đã bỏ `\r\n` ở cuối):

1. Ghi vào `a.txt` bằng **`fprintf`**: `"%03d|%s\n"` với `i` và `text`. Gọi giá trị trả về là `ra`.
2. Dựng vào `char rec[96]` bằng **`sprintf`** cùng định dạng đó, rồi ghi vào `b.txt` bằng **`fwrite`** đúng độ dài. Gọi giá trị trả về của `sprintf` là `rb`.
3. In ra `stdout` dòng `<i>: fprintf=<ra> sprintf=<rb>`.

Sau khi hết `stdin`: **đóng cả hai tệp**, rồi mở lại từng tệp ở chế độ `"rb"` để đo kích thước (`fseek` tới cuối rồi `ftell`) và so sánh nội dung hai tệp.
In dòng:
```
a.txt=<kích thước> b.txt=<kích thước> returned=<tổng các ra> same=<yes|no>
```
`same=yes` khi hai tệp giống nhau từng byte. Cuối cùng in dòng `--- a.txt ---` rồi nội dung của `a.txt` (đọc lại từ tệp bằng `fgets`, in bằng `fputs`).

## Ví dụ

Đầu vào:
```
hello
50% off

x
```
Đầu ra:
```
1: fprintf=10 sprintf=10
2: fprintf=12 sprintf=12
3: fprintf=5 sprintf=5
4: fprintf=6 sprintf=6
a.txt=33 b.txt=33 returned=33 same=yes
--- a.txt ---
001|hello
002|50% off
003|
004|x
```
Với `001|hello\n`: 3 chữ số, `|`, 5 chữ, `\n` = 10 ký tự, không tính `'\0'`.

## Ràng buộc và bộ chấm kiểm tra
- Tối đa 100 000 dòng; mỗi dòng 0 đến 60 ký tự, không có byte `0x00`; dòng có thể kết thúc bằng `\r\n`, dòng cuối có thể không có `\n`. Với `i` từ 1000 trở lên, `%03d` in nhiều hơn 3 chữ số: vẫn đúng.
- Có test rỗng (không dòng nào: hai tệp rỗng), test dòng chứa `%s`, `%d`, `%n`, test 20 000 dòng (hơn dung lượng một bộ đệm `FILE`).
- Quên `fclose` trước khi mở lại tệp sẽ cho kích thước sai (ở test nhỏ là 0). `fwrite(rec, 1, sizeof rec, ...)` hoặc ghi cả `'\0'` làm `b.txt` khác `a.txt`.
- Bộ đệm `rec` phải là 96 byte. Chạy bản gỡ lỗi (ASan) sẽ bắt ghi tràn.

## Kiến thức nền
`fprintf` = `sprintf` + `fwrite` đúng độ dài, cộng thêm việc tự lo bộ đệm của luồng. Khi không có `FILE *` (socket, fd), chỉ còn cách `sprintf`/`snprintf` rồi gửi đúng `n` byte.
