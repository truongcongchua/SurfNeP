# CSDL tài khoản dạng tệp văn bản

Đây là khuôn mẫu của `accounts.txt` và `wallets.txt` trong bài tập lớn: **nạp tệp vào bộ nhớ, xử lý lệnh, ghi lại tệp**.
Hàm nhận luồng `FILE *` thay vì dùng `stdin`/`stdout` để bộ chấm điều khiển được đầu vào.

## Đề bài

Viết hàm (không viết `main`):

```c
int db_run(const char *path, FILE *in, FILE *out);
```

**1. Nạp.** Mở `path` (nếu không có thì CSDL rỗng). Mỗi dòng có đúng 3 trường `user pass balance` (`balance` là số nguyên 64 bit,
`user` và `pass` dài tối đa 31 ký tự). Dòng trống hoặc sai khuôn dạng bị **bỏ qua** (và biến mất khi ghi lại). Giữ tối đa 1000 tài khoản đầu tiên.

**2. Xử lý lệnh.** Đọc từng dòng từ `in` bằng `fgets` (dòng ≤ 200 ký tự, có thể kết thúc `\r\n`), bỏ dòng trống. Mỗi dòng không trống
in **đúng một** dòng phản hồi ra `out`. Các từ trong lệnh cách nhau bởi một hay nhiều dấu cách; lệnh phân biệt hoa thường:

| Lệnh | Phản hồi |
|---|---|
| `GET <user>` | `OK <pass> <balance>` hoặc `ERR NOUSER` |
| `ADD <user> <pass> <balance>` | `OK`; `ERR EXISTS` nếu đã có `user`; `ERR FULL` nếu đã đủ 1000 tài khoản |
| `SET <user> <balance>` | `OK` hoặc `ERR NOUSER` |
| `DEL <user>` | `OK` hoặc `ERR NOUSER` (các tài khoản còn lại giữ **nguyên thứ tự**) |
| `QUIT` | `BYE`, rồi **dừng** đọc lệnh |
| lệnh trên nhưng sai số đối số, `balance` không phải số nguyên (`12abc`, `1.5`, rỗng), hoặc `user`/`pass` dài hơn 31 ký tự | `ERR SYNTAX` |
| từ đầu dòng không phải lệnh nào ở trên | `ERR UNKNOWN` |

`ADD` thêm vào **cuối** danh sách.

**3. Ghi lại.** Khi gặp `QUIT` **hoặc hết `in`**, ghi toàn bộ CSDL ra `path` (chế độ `"w"`), mỗi tài khoản một dòng `user pass balance`
theo thứ tự hiện tại. Trả về số tài khoản đã ghi, hoặc `-1` nếu không mở được `path` để ghi.

## Ví dụ

`accounts.txt`:
```
admin secret 1000
guest nopass 50
```
Lệnh vào `in`:
```
GET guest
ADD sv1 pw 7
ADD sv1 pw 8
DEL admin
SET guest 99
LOGIN x
QUIT
```
Phản hồi ra `out`:
```
OK nopass 50
OK
ERR EXISTS
OK
OK
ERR UNKNOWN
BYE
```
Tệp sau đó: `guest nopass 99` rồi `sv1 pw 7`, hàm trả `2`.

## Ràng buộc và bộ chấm kiểm tra
- Số dư là số 64 bit (có số âm, có số trên 2^40): in bằng `%lld`.
- Tệp có thể rỗng, thiếu `\n` ở cuối, có dòng trống hoặc dòng hỏng; có thể có đủ 1000 tài khoản.
- Phải **đọc xong tệp rồi mới mở để ghi**: mở `"w"` sớm sẽ xoá mất dữ liệu chưa đọc.
- Hết `in` mà không có `QUIT` vẫn phải ghi lại tệp.
- Bộ chấm gọi hàm hàng trăm lần: quên `fclose` (tệp CSDL) sẽ bị bắt.

## Kiến thức nền
Mẫu "nạp → sửa trong RAM → ghi lại cả tệp" đơn giản và an toàn cho dữ liệu nhỏ. Không bao giờ sửa trực tiếp trên tệp đang đọc.
