# So khớp lệnh và tìm trong chuỗi

| Hàm | Trả về |
|---|---|
| `int strcmp(a, b)` | **0 khi bằng nhau**; âm/dương khi khác (nên `if (strcmp(a, b))` là "khác nhau") |
| `int strncmp(a, b, n)` | như `strcmp` nhưng chỉ so `n` ký tự đầu: so khớp **tiền tố** |
| `char *strchr(s, c)` | con trỏ tới lần xuất hiện **đầu tiên** của ký tự `c`, hoặc `NULL` |
| `char *strrchr(s, c)` | con trỏ tới lần xuất hiện **cuối cùng**, hoặc `NULL` |
| `char *strstr(s, sub)` | con trỏ tới lần xuất hiện đầu tiên của chuỗi con `sub`, hoặc `NULL` |

Đừng dùng `==` để so sánh chuỗi. Vị trí của kết quả là `p - s` (chỉ khi `p != NULL`).

## Đề bài

Có sẵn bảng 6 mục (chỉ số bắt đầu từ 0):

```
0 apple   1 banana   2 grape   3 apple pie   4 pineapple   5 cherry
```

Mỗi dòng `stdin` (bỏ `\r\n`) là một lệnh, phân biệt hoa thường. In đúng một dòng cho mỗi lệnh:

| Lệnh | Kết quả |
|---|---|
| `QUIT` (đúng nguyên dòng) | `BYE`, rồi **dừng** (bỏ qua các dòng sau) |
| `LIST` (đúng nguyên dòng) | `ITEMS apple,banana,grape,apple pie,pineapple,cherry` |
| `GET <tên>` | `FOUND <chỉ số>` nếu `<tên>` **trùng hoàn toàn** một mục, ngược lại `MISSING` |
| `FIND <chuỗi>` | `MATCH <chỉ số> <chỉ số> ...` (tăng dần) cho mọi mục **chứa** `<chuỗi>`; không có thì `NOMATCH` |
| `EXT <tên tệp>` | `EXT <phần sau dấu chấm CUỐI CÙNG>`; không có dấu chấm, hoặc sau dấu chấm không có gì: `NOEXT` |
| `HOST <chuỗi>` | nếu có **đúng một** `@`, có ít nhất 1 ký tự trước và sau nó: `USER <phần trước> HOST <phần sau>`; ngược lại `BAD` |
| mọi thứ khác | `UNKNOWN` |

Sau `GET`, `FIND`, `EXT`, `HOST` là **đúng một** dấu cách, rồi tham số có **ít nhất 1 ký tự** (tham số có thể chứa dấu cách).
`GET`, `GET ` (không tham số) hay `GETX apple` đều là `UNKNOWN`.

## Ví dụ

Đầu vào:
```
GET apple pie
GET app
FIND apple
EXT archive.tar.gz
HOST an@hust.edu.vn
HOST a@@b
QUIT now
QUIT
LIST
```
Đầu ra:
```
FOUND 3
MISSING
MATCH 0 3 4
EXT gz
USER an HOST hust.edu.vn
BAD
UNKNOWN
BYE
```
(`LIST` không được in: đã dừng sau `QUIT`.)

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài tối đa 200 ký tự; có thể có dòng rỗng (→ `UNKNOWN`), `\r\n`, dòng cuối không có `\n`.
- `QUIT` hay `LIST` kèm thêm ký tự khác (`QUIT now`, `QUITX`, `LIST `) là `UNKNOWN`.
- `FIND` phải tìm **chuỗi con ở bất kỳ vị trí nào**, không chỉ ở đầu: `FIND pie` khớp mục 3, `FIND apple` khớp cả mục 4.
- Đầu vào có thể không có `QUIT` (đọc tới hết dữ liệu).

## Kiến thức nền
`strncmp(line, "GET", 3) == 0` cũng đúng với `GETX`, `GETAWAY`... Nếu lệnh có tham số, hãy so cả dấu cách: `strncmp(line, "GET ", 4)`.
