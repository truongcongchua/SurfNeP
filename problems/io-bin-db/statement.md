# CSDL bản ghi cố định trong tệp nhị phân

Bài tổng hợp của nhóm hàm tệp nhị phân. Dữ liệu sống **trong tệp**, mỗi lệnh đọc/ghi thẳng vào tệp, không nạp cả cơ sở dữ liệu vào bộ nhớ.

Ba kỹ thuật mới so với các bài trước:

- **Sửa tại chỗ:** mở `"r+b"`, `fseek` tới đúng hàng rồi `fwrite` đè lên. Giữa một lần đọc và một lần ghi trên cùng `FILE *` phải gọi `fseek` (hoặc `fflush`).
- **Xoá mềm:** không dịch các hàng phía sau, chỉ đặt cờ `deleted = 1` trên hàng đó.
- **Dọn tệp bằng `rename`:** chép các hàng còn sống sang một tệp tạm, rồi `rename(tạm, tệp_thật)` để thay thế tệp thật. `rename` là thao tác nguyên tử, và tệp tạm sẽ **biến mất** sau đó.

```c
int rename(const char *oldpath, const char *newpath);   // 0 là thành công; newpath bị thay thế
```

## Đề bài

Có sẵn tệp tiêu đề `bindb.h`:

```c
#include "bindb.h"
typedef struct { int id; char name[24]; double balance; int deleted; } Row;   // sizeof(Row) == 48
```

Tệp CSDL là một mảng `Row` liên tiếp (ảnh nhị phân). Một hàng **còn sống** khi `deleted == 0`; có thể có nhiều hàng cùng `id`, nhưng tối đa một hàng còn sống cho mỗi `id`.

Viết hàm (không viết `main`):

```c
int bindb_run(const char *path, FILE *in, FILE *out);
```

Mở `path` đọc/ghi nhị phân (chưa có thì **tạo tệp rỗng**; không mở/tạo được thì trả `-1` ngay). Đọc từng dòng lệnh từ `in` (`fgets`, ≤ 200 ký tự, có thể
`\r\n`, bỏ dòng trống; các từ cách nhau một hay nhiều dấu cách), mỗi lệnh in phản hồi ra `out` (trừ `LIST`, in thêm các dòng sau dòng đầu):

| Lệnh | Phản hồi |
|---|---|
| `ADD <id> <tên> <số dư>` | thêm một hàng **vào cuối tệp** (`deleted = 0`) rồi in `OK`; nếu đã có hàng sống cùng `id`: `ERR EXISTS` |
| `GET <id>` | `OK <id> <tên> <số dư %.2f>` hoặc `ERR NOTFOUND` |
| `UPD <id> <số dư>` | **ghi đè tại chỗ** số dư của hàng sống đó rồi in `OK`, hoặc `ERR NOTFOUND` |
| `DEL <id>` | đặt `deleted = 1` **tại chỗ** rồi in `OK`, hoặc `ERR NOTFOUND` |
| `COUNT` | `OK <số hàng sống>` |
| `LIST` | `OK <k>` rồi `k` dòng `<id> <tên> <số dư %.2f>` theo thứ tự trong tệp, chỉ các hàng sống |
| `COMPACT` | bỏ các hàng đã xoá khỏi tệp (qua tệp tạm `<path>.tmp` rồi `rename`); in `OK <số hàng đã bỏ>`; tệp tạm **không được còn lại** |
| `QUIT` | `BYE`, rồi dừng |
| đúng tên lệnh nhưng sai số đối số, hoặc `id` không phải 1–9 chữ số, tên dài hơn 23 ký tự, số dư không phải số thập phân (`12abc`, `1.2.3`, `-`) | `ERR SYNTAX` |
| lệnh khác | `ERR UNKNOWN` |

`số dư` là số thực dạng `-12` hay `3.75` (dấu `-` tuỳ chọn, phần thập phân tuỳ chọn). Khi hết `in` hoặc sau `QUIT`: đóng tệp và **trả về số hàng sống**.

## Ví dụ

Tệp có 3 hàng `1 u0 0.00`, `2 u1 2.50`, `3 u2 5.00`. Lệnh: `DEL 2`, `ADD 2 mid 9`, `GET 2`, `LIST`, `COMPACT`, `COUNT`:

```
OK
OK
OK 2 mid 9.00
OK 3
1 u0 0.00
3 u2 5.00
2 mid 9.00
OK 1
OK 3
```
Sau `COMPACT` tệp chỉ còn 3 hàng (hàng `2 u1` đã xoá bị bỏ); hàm trả `3`.

## Ràng buộc và bộ chấm kiểm tra
- Tệp từ 0 đến 20000 hàng; tới vài nghìn lệnh. Bộ chấm in toàn bộ các hàng của tệp (`DUMP`: id, tên, số dư, cờ xoá) sau mỗi lần chạy, và kiểm tra tệp `path.tmp` không còn.
- Gọi hàm hai lần liên tiếp trên cùng một tệp: lần hai phải thấy kết quả của lần một. Gọi hàng trăm lần: quên `fclose` sẽ bị bắt.
- Bộ chấm không dùng `HASH` trên tệp này (byte đệm trong `Row` không được kiểm tra), chỉ các trường.

## Kiến thức nền
Mọi thao tác (ADD, GET, UPD, DEL) đều đọc **tuần tự** từ đầu tệp để tìm hàng; với `UPD`/`DEL` hãy nhớ **vị trí byte** của hàng vừa tìm được rồi `fseek` về đó trước khi `fwrite`.
