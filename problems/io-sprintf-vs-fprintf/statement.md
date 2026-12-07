# Cùng định dạng, hai đích đến (sprintf và fprintf)

Họ `printf` có cùng cách viết định dạng (`%s`, `%d`, `%.1f`...), chỉ **khác nơi ghi kết quả**:

```c
int printf (const char *fmt, ...);                 // ghi ra stdout
int fprintf(FILE *fp, const char *fmt, ...);       // ghi ra luồng fp (stdout, stderr, tệp...)
int sprintf(char *buf, const char *fmt, ...);      // ghi vào chuỗi buf, KHÔNG hiện lên màn hình
```

| | `fprintf` | `sprintf` |
|---|---|---|
| Đích | luồng `FILE *` | mảng `char` do bạn cấp |
| `'\0'` kết thúc | không có khái niệm này | **tự thêm** vào cuối `buf` |
| Giá trị trả về | số ký tự đã ghi (âm nếu lỗi) | số ký tự ghi vào `buf`, **không tính `'\0'`** |
| `'\n'` trong định dạng | được tính vào giá trị trả về | được tính vào giá trị trả về |
| Giới hạn kích thước | không cần | **không có**: `buf` phải đủ chỗ (xem `snprintf`) |

Sau `sprintf` thì `buf` chỉ là một chuỗi trong bộ nhớ. Muốn thấy nó thì phải in ra (`puts`, `fputs`, `printf("%s", buf)`).
Với `sprintf` hợp lệ, giá trị trả về luôn bằng `strlen(buf)`.

## Đề bài

Mỗi dòng `stdin` là một bản ghi `<tên> <tuổi> <điểm>`: tên không có dấu cách (tối đa 30 ký tự), tuổi là số nguyên, điểm là số thực.
Dòng trống thì bỏ qua. Với mỗi bản ghi, làm đúng ba việc **theo thứ tự**:

1. Dùng `sprintf` dựng vào `char buf[128]` chuỗi `"<tên> (<tuổi>) <điểm %.1f>"` (**không** có `'\n'`), lưu giá trị trả về `n1`.
2. Dùng `fprintf(stdout, ...)` in ra cùng nội dung đó **kèm `'\n'`**, lưu giá trị trả về `n2`.
3. In dòng `sprintf=<n1> fprintf=<n2> buf=[<buf>]`.

Vì sao phải có cả hai? `buf` chưa hiện gì cho đến bước 3, còn `fprintf` đã in ngay; và `n2 = n1 + 1` vì `'\n'` được tính.

## Ví dụ

Đầu vào:
```
An 20 8.5
Binh 21 7.25
```
Đầu ra:
```
An (20) 8.5
sprintf=11 fprintf=12 buf=[An (20) 8.5]
Binh (21) 7.2
sprintf=13 fprintf=14 buf=[Binh (21) 7.2]
```
(`7.25` in bằng `%.1f` thành `7.2`: `printf` làm tròn theo giá trị nhị phân thật của số.)

## Ràng buộc và bộ chấm kiểm tra
- Tên 1 đến 30 ký tự, có thể chứa `%`; tuổi từ -999 đến 999; điểm thập phân có thể âm. Dòng có thể kết thúc bằng `\r\n`, dòng cuối có thể không có `\n`.
- Có test với tên dài đúng 30 ký tự (bộ đệm 128 byte vẫn đủ), tên chứa `%s`, `%d`, `%n`: không được dùng dữ liệu người dùng làm chuỗi định dạng.
- Có test đầu vào rỗng và test nhiều nghìn bản ghi.

## Kiến thức nền
`fprintf(stdout, fmt, ...)` giống hệt `printf(fmt, ...)`. Khác biệt cốt lõi chỉ là đối số đầu tiên: `FILE *` hay `char *`.
Nhầm hai hàm này (ví dụ `sprintf(stdout, ...)`, hay `fprintf(buf, ...)`) là lỗi kinh điển, và trình biên dịch thường chỉ cảnh báo.
