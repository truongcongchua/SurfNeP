# Xử lý lệnh thư viện (chưa có mạng)

Bài khởi động cho đề thi thử 6 (`mock-library-tcp`, `mock-library-client`). Như `bank-engine`, bài này tách riêng phần
**logic giao thức**: đọc lệnh từ **stdin**, ghi phản hồi ra **stdout**, **một phiên duy nhất**, chưa có socket.

Việc đầu tiên là in `200 OK` (lời chào). Sau đó mỗi dòng lệnh in ra phản hồi tương ứng, cho tới khi gặp `QUIT` hoặc hết dữ liệu.

| Mã sách | Tên sách | Số bản |
|---|---|---|
| `B01` | `Lap_trinh_mang` | 2 |
| `B02` | `Mang_may_tinh` | 1 |
| `B03` | `He_dieu_hanh` | 3 |
| `B04` | `Co_so_du_lieu` | 1 |
| `B05` | `Lap_trinh_C` | 2 |
| `B06` | `Cau_truc_du_lieu` | 1 |

Bạn đọc hợp lệ: `sv01`, `sv02`, …, `sv32` (không có mật khẩu). Mỗi bạn đọc mượn **tối đa 3 cuốn** cùng lúc, mỗi mã sách tối đa 1 bản.
Sách đang mượn là của **bạn đọc**, không mất đi khi đổi người đăng nhập bằng `LOGIN` khác (`LOGIN sv02` rồi lại `LOGIN sv01` thì
`sv01` vẫn thấy sách mình đã mượn).

## Lệnh

| Lệnh | Phản hồi thành công |
|---|---|
| `LOGIN <bạn đọc>` | `200 OK` |
| `SEARCH <từ khoá>` | `200 OK`, rồi mỗi sách khớp một dòng `mã\|tên\|số bản còn lại` (theo thứ tự mã sách), rồi dòng `END` |
| `BORROW <mã sách>` | `200 OK`, số bản còn lại giảm 1 |
| `RETURN <mã sách>` | `200 OK`, số bản còn lại tăng 1 |
| `MYBOOKS` | `200 OK`, rồi mỗi sách đang mượn một dòng `mã\|tên` (theo **thứ tự mượn**, cũ nhất trước), rồi `END` |
| `QUIT` | `200 OK`, rồi thoát chương trình |

- `SEARCH` **không** cần đăng nhập. Sách khớp khi tên sách **chứa** từ khoá, **không phân biệt hoa thường**
  (`lap`, `LAP`, `Lap_trinh` đều khớp `B01` và `B05`). Không sách nào khớp thì trả `404 NOT_FOUND` (một dòng).
- `BORROW`, `RETURN`, `MYBOOKS` cần đăng nhập. `MYBOOKS` khi chưa mượn gì là hai dòng `200 OK` và `END`.
- Trả một cuốn ở giữa danh sách thì các cuốn còn lại giữ nguyên thứ tự.

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại, dòng trống, sai số thành phần |
| `401 NOT_LOGGED_IN` | `BORROW` / `RETURN` / `MYBOOKS` khi chưa đăng nhập |
| `403 INVALID_ACCOUNT` | `LOGIN` với tên không phải `sv01`…`sv32` |
| `403 LIMIT_EXCEEDED` | `BORROW` khi bạn đọc đang mượn đủ 3 cuốn |
| `404 BOOK_NOT_FOUND` | `BORROW` / `RETURN` mã sách không tồn tại |
| `404 NOT_FOUND` | `SEARCH` không sách nào khớp |
| `409 ALREADY_BORROWED` | `BORROW` cuốn bạn đọc đang mượn |
| `409 NOT_AVAILABLE` | `BORROW` khi sách không còn bản nào |
| `409 NOT_BORROWED` | `RETURN` cuốn bạn đọc không mượn |

Thứ tự kiểm tra của `BORROW`: `400` → `401` → `404 BOOK_NOT_FOUND` → `409 ALREADY_BORROWED` → `403 LIMIT_EXCEEDED` → `409 NOT_AVAILABLE`.
Của `RETURN`: `400` → `401` → `404` → `409 NOT_BORROWED`. Lỗi thì **không** thay đổi dữ liệu.

## Ràng buộc
- Các thành phần cách nhau bằng dấu cách (test không dùng nhiều dấu cách liền nhau hay tab). Tên lệnh, mã sách, tên bạn đọc phân biệt hoa thường
  (`sv1`, `SV01`, `sv001`, `b01`, `B1` đều sai) và phải khớp **cả chuỗi**. Chỉ **từ khoá của `SEARCH`** không phân biệt hoa thường.
- Từ khoá `SEARCH` là một từ không có dấu cách, có thể chứa `_` (`du_lieu`). `SEARCH` thiếu hay thừa thành phần là `400`.
- `QUIT x`, `MYBOOKS x`… (thừa thành phần) là `400`. Dòng rỗng là `400 BAD_REQUEST`.
- Dòng có thể kết thúc bằng `\r\n` (bỏ đúng một `\r`), dòng cuối có thể không có `\n`. Mỗi dòng tối đa 1000 byte. Hết dữ liệu mà không có `QUIT` thì
  kết thúc bình thường, không in thêm gì.

## Ví dụ

```
(chương trình in)   200 OK
stdin: SEARCH lap                   in: 200 OK
                                        B01|Lap_trinh_mang|2
                                        B05|Lap_trinh_C|2
                                        END
stdin: LOGIN sv01                   in: 200 OK
stdin: BORROW B02                   in: 200 OK
stdin: BORROW B02                   in: 409 ALREADY_BORROWED
stdin: MYBOOKS                      in: 200 OK
                                        B02|Mang_may_tinh
                                        END
stdin: QUIT                         in: 200 OK
```

## Gợi ý
- Tìm "tên chứa từ khoá không phân biệt hoa thường": hạ chữ thường cả hai bằng `tolower` rồi `strstr`, hoặc tự duyệt từng vị trí.
- Danh sách sách đang mượn của mỗi bạn đọc: mảng 3 phần tử + biến đếm, **riêng cho từng bạn đọc**. `RETURN` ở giữa thì dồn các phần tử sau lên.
- Thứ tự kiểm tra lỗi quan trọng: bạn đọc đã mượn đủ 3 cuốn mà mượn thêm cuốn đã hết bản thì lỗi là `403 LIMIT_EXCEEDED`, không phải `409 NOT_AVAILABLE`.
