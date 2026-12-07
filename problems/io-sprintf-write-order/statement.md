# Trộn write() và fprintf(stdout) mà giữ đúng thứ tự

Có hai đường để đưa chữ ra `stdout`, và chúng **không cùng một hàng đợi**:

```c
// Đường 1: qua stdio. fprintf ghi vào bộ đệm của FILE, bộ đệm đẩy xuống fd 1 SAU.
int n = fprintf(stdout, "[%d] %s\n", seq, text);

// Đường 2: thẳng vào file descriptor 1. Không bộ đệm. Cần buffer và độ dài do sprintf cung cấp.
char buf[64];
int n = sprintf(buf, "[%d] %s\n", seq, text);
write(1, buf, n);                      // đúng n byte: không phải sizeof buf, không phải strlen(text)
```

| | `fprintf(stdout, ...)` | `sprintf` + `write(1, ...)` |
|---|---|---|
| Chữ đi đâu trước | bộ đệm `stdout` trong tiến trình | thẳng ra fd 1 (hệ điều hành) |
| Khi nào chữ thực sự ra | khi bộ đệm đầy, khi `fflush`, khi thoát | ngay lúc `write` trả về |
| Cần độ dài? | không | **có**: lấy từ giá trị trả về của `sprintf` |

Khi `stdout` là **tệp hoặc pipe** (trong bộ chấm, và khi bạn gửi dữ liệu qua mạng) thì `stdout` được đệm hoàn toàn (khoảng 4 KB).
Nếu bạn trộn hai đường mà không làm gì thêm, chữ của `write` ra **trước** chữ của `fprintf` đã gọi trước đó:
đầu ra đảo thứ tự. Trên màn hình thì không thấy lỗi, vì khi đó `stdout` đệm theo dòng.

## Đề bài

Mỗi dòng `stdin` có dạng `<C> <văn bản>` với `C` là một chữ cái, theo sau là **đúng một dấu cách**, rồi văn bản (0 đến 40 ký tự, có thể chứa dấu cách và `%`).
Đánh số các dòng từ 1 (mọi dòng đều được đánh số). Với dòng thứ `seq`:

- `C = 'W'`: dùng **`sprintf`** dựng `"[<seq>] <văn bản>\n"` vào `char buf[64]`, rồi **`write(1, buf, n)`** với `n` là giá trị `sprintf` trả về. Cộng `n` vào `wbytes`.
- `C = 'F'`: dùng **`fprintf(stdout, "[%d] %s\n", seq, ...)`**. Cộng giá trị trả về vào `fbytes`.
- Chữ cái khác: không in gì (nhưng dòng vẫn được đánh số).

Hết `stdin` thì dùng `fprintf(stdout, ...)` in dòng cuối `W=<wbytes> F=<fbytes>`.

**Đầu ra phải theo đúng thứ tự dòng đầu vào**, dù có xen kẽ `W` và `F`.

## Ví dụ

Đầu vào:
```
W alpha
F beta
X ignored
W 50% done
F end
```
Đầu ra:
```
[1] alpha
[2] beta
[4] 50% done
[5] end
W=23 F=17
```
(`[1] alpha\n` = 10 byte và `[4] 50% done\n` = 13 byte, nên `W=10+13=23`; `[2] beta\n` = 9 byte và `[5] end\n` = 8 byte, nên `F=9+8=17`.)

## Ràng buộc và bộ chấm kiểm tra
- Tối đa 100 000 dòng; mỗi dòng dài tối đa 42 ký tự (không tính `\r\n`); dòng có thể kết thúc bằng `\r\n`, dòng cuối có thể không có `\n`.
- Có test chỉ có `W`, chỉ có `F`, xen kẽ `W F W F`, các cụm dài cùng loại, và test 20 000 dòng xen kẽ ngẫu nhiên (vượt dung lượng bộ đệm `stdout`).
- `stdout` của bài nộp là một tệp. Không đọc được thứ tự đúng bằng cách thử trên màn hình: cần hiểu bộ đệm.
- `buf` phải là 64 byte; chạy bản gỡ lỗi (ASan) sẽ bắt ghi tràn.
- Dùng cả hai hàm đúng như đề: `W` phải đi bằng `sprintf` + `write`, `F` phải đi bằng `fprintf`.

## Kiến thức nền
Quy tắc an toàn: **trước mỗi lần `write(1, ...)` phải `fflush(stdout)`** để đẩy phần còn lại của bộ đệm stdio xuống trước. Hoặc chỉ dùng một đường duy nhất cho cả chương trình.
Trong bài mạng của bạn: `fprintf` lên `FILE *` bọc quanh socket (`fdopen`) cần `fflush` trước mỗi lần `recv` chờ phản hồi; còn `send(sock, buf, n, 0)` với `n` từ `sprintf` thì đi ngay.
