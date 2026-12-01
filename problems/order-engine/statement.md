# Xử lý lệnh đặt hàng (chưa có mạng)

Đây là bài khởi động cho đề thi thử **Đặt hàng qua TCP Socket**. Phần khó nhất của đề đó nằm ở *logic giao thức*:
nhận một dòng lệnh, kiểm tra theo đúng thứ tự, trả đúng mã. Bài này chỉ làm đúng việc đó, **chưa có mạng**:
đọc các dòng lệnh từ `stdin`, coi chúng là các lệnh của **một** client trên **một** kết nối, in phản hồi ra `stdout`.

## Dữ liệu cố định (khai báo thẳng trong chương trình)

| Mã | Tên | Đơn giá (VNĐ) | Tồn kho ban đầu |
|---|---|---|---|
| `P01` | `Mouse` | 100000 | 10 |
| `P02` | `Keyboard` | 200000 | 20 |
| `P03` | `Monitor` | 2000000 | 5 |

Tài khoản hợp lệ: `user01`, `user02`, …, `user32` (không có mật khẩu).

## Chương trình làm gì

1. Việc đầu tiên: in `200 OK` (lời chào khi kết nối thành công). Ban đầu **chưa đăng nhập**.
2. Với mỗi dòng của `stdin` (bỏ `\n`, rồi bỏ đúng một `\r` cuối dòng), xử lý như bảng dưới và in phản hồi.
3. Gặp `QUIT` thì in `200 OK` rồi **dừng hẳn**: các dòng phía sau bị bỏ qua. Hết `stdin` mà không có `QUIT` thì dừng.

Dòng lệnh gồm các thành phần cách nhau bằng dấu cách (test không dùng nhiều dấu cách liền nhau hay tab). Tên lệnh
phân biệt hoa thường.

| Lệnh | Phản hồi thành công |
|---|---|
| `LOGIN <tên>` | `200 OK`, từ giờ đã đăng nhập |
| `LIST` | `200 OK`, rồi mỗi sản phẩm một dòng `mã\|tên\|đơn giá\|tồn kho` (theo thứ tự P01, P02, P03, tồn kho *hiện tại*), rồi dòng `END` |
| `ORDER <mã> <số lượng>` | `200 OK <tổng tiền>` (tổng tiền = đơn giá × số lượng), đồng thời giảm tồn kho |
| `QUIT` | `200 OK`, rồi dừng |

## Lỗi

| Phản hồi | Khi nào |
|---|---|
| `400 BAD_REQUEST` | Dòng trống; lệnh không tồn tại; sai số thành phần (ví dụ `LIST x`, `ORDER P01`); số lượng không hợp lệ |
| `401 NOT_LOGGED_IN` | `LIST` hoặc `ORDER` khi chưa đăng nhập |
| `403 INVALID_ACCOUNT` | `LOGIN` với tên không phải `user01`…`user32` |
| `404 PRODUCT_NOT_FOUND` | `ORDER` với mã sản phẩm không tồn tại (phân biệt hoa thường: `p01` là không tồn tại) |
| `409 INSUFFICIENT_STOCK` | `ORDER` với số lượng lớn hơn tồn kho hiện tại (kể cả khi tồn kho đã bằng 0) |

**Thứ tự kiểm tra của `ORDER`** (gặp lỗi nào trước thì trả lỗi đó): `400` (sai số thành phần hoặc số lượng không
hợp lệ) → `401` → `404` → `409`. Lỗi thì **không** thay đổi tồn kho.

- Số lượng hợp lệ: gồm 1–9 chữ số thập phân (không dấu, không chữ khác), **giá trị ≥ 1**. Cho phép số 0 đứng đầu
  (`01` là 1); `0`, `00`, `-1`, `+1`, `1x`, `1.5` và chuỗi 10 chữ số trở lên đều không hợp lệ (`400`).
- `LOGIN` thất bại (`403`) **không** đổi trạng thái: nếu trước đó đã đăng nhập thì vẫn đang đăng nhập.
  `LOGIN` thành công khi đã đăng nhập chỉ đổi tài khoản, vẫn là đã đăng nhập.
- `QUIT` không cần đăng nhập. `QUIT x` (thừa thành phần) là `400`.

## Ví dụ

Đầu vào:
```
LIST
LOGIN user01
LIST
ORDER P01 2
ORDER P01 20
ORDER P09 1
ORDER P01 0
QUIT
LIST
```
Đầu ra:
```
200 OK
401 NOT_LOGGED_IN
200 OK
200 OK
P01|Mouse|100000|10
P02|Keyboard|200000|20
P03|Monitor|2000000|5
END
200 OK 200000
409 INSUFFICIENT_STOCK
404 PRODUCT_NOT_FOUND
400 BAD_REQUEST
200 OK
```
(`LIST` cuối bị bỏ qua vì đã `QUIT`.)

## Ràng buộc
- Mỗi dòng tối đa 4000 byte; có thể kết thúc bằng `\r\n`; dòng cuối có thể không có `\n`; có thể có dòng trống.
- Có thể có byte lạ (mã ≥ 0x80) nhưng không có byte `0x00`.
- Tổng tiền tối đa 10 000 000 (vì số lượng ≤ tồn kho ≤ 20) nên `int` là đủ, nhưng hãy **kiểm tra số lượng
  trước khi nhân**: chuỗi 9 chữ số vẫn phải được đọc đúng để so với tồn kho.

## Gợi ý
Viết các hàm nhỏ `valid_user`, `parse_qty`, `find_product` rồi ghép lại. Không dùng một `if` khổng lồ: mỗi mã lỗi
là một nhánh rõ ràng, theo đúng thứ tự trong đề. Lời giải của bài này sẽ gần như được dùng lại nguyên si làm
"bộ não" của server trong *mock-order-tcp*.
