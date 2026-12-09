# Debug 4a: Server đặt hàng bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 4b: Client đặt hàng bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Tôi gõ lệnh tay thì ổn, nhưng khi nhiều người đặt hàng cùng lúc thì tồn kho bị trừ thiếu, có hàng bán quá số có."
> "Một lúc sau có phản hồi lạ, như 400 cho lệnh mình gõ đúng, hoặc trả lời nhầm sang người khác."
> "Đặt 'ORDER P01 -1' hoặc 'ORDER P01 1x' mà vẫn được, đề thì bảo 400."
> "Chưa đăng nhập mà gõ 'ORDER P01 abc' thì nhận 401, đề thì bảo kiểm tra theo thứ tự 400 trước."
> "Khi đủ 32 người, người thứ 33 nhận 503 nhưng kết nối không đóng, rồi số chỗ trống bị lệch sau đó."

**Code khung có 6 lỗi.** Nhiều lỗi là **lỗi đa luồng**: chạy tay một client thì đúng, chỉ sai khi nhiều client cùng lúc. Hãy dùng `tools/order_check.py` và ThreadSanitizer (`-fsanitize=thread`).

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 6 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Viết server **đặt hàng** chạy bằng `./server <cổng>`, phục vụ **đồng thời tối đa 32 client**. Khách hàng đăng nhập,
xem danh sách sản phẩm và đặt mua. Dữ liệu khai báo thẳng trong chương trình, không đọc/ghi tệp, và trở về ban đầu mỗi
khi khởi động lại server.

| Mã | Tên | Đơn giá (VNĐ) | Tồn kho ban đầu |
|---|---|---|---|
| `P01` | `Mouse` | 100000 | 10 |
| `P02` | `Keyboard` | 200000 | 20 |
| `P03` | `Monitor` | 2000000 | 5 |

Tài khoản hợp lệ: `user01`, `user02`, …, `user32` (không có mật khẩu).

Được dùng bất kỳ kỹ thuật nào trong code mẫu: `select`, đa luồng (nhớ mutex), v.v.

## Kết nối
- Còn chỗ (đang có ít hơn 32 client): gửi `200 OK`. Ngược lại gửi `503 SERVER_BUSY` rồi đóng kết nối đó.
- Client rời đi (bằng `QUIT` hoặc đóng đột ngột) thì giải phóng chỗ. Kho **không** được hoàn lại.
- Kết nối mới luôn ở trạng thái **chưa đăng nhập**, kể cả khi dùng lại chỗ của client cũ. Trạng thái đăng nhập là
  riêng của **từng kết nối**; nhiều kết nối được dùng chung một tài khoản.

## Giao thức
Mỗi yêu cầu và mỗi dòng phản hồi kết thúc bằng `\n`. Client chờ nhận hết phản hồi trước khi gửi lệnh tiếp theo
(nhưng bộ chấm vẫn có thể gửi dồn nhiều lệnh một lúc, hãy xử lý đúng).

| Lệnh | Phản hồi thành công |
|---|---|
| `LOGIN <tên>` | `200 OK` |
| `LIST` | `200 OK`, rồi mỗi sản phẩm một dòng `mã\|tên\|đơn giá\|tồn kho`, rồi dòng `END` |
| `ORDER <mã> <số lượng>` | `200 OK <tổng tiền>`, tồn kho giảm đi đúng số lượng |
| `QUIT` | `200 OK`, rồi đóng kết nối |

`LIST` và `ORDER` chỉ dùng được sau khi đăng nhập. `LIST` luôn liệt kê đủ ba sản phẩm theo thứ tự `P01`, `P02`,
`P03` với tồn kho **hiện tại** (kể cả khi bằng 0). Tổng tiền = đơn giá × số lượng.

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại, dòng trống, sai số thành phần, số lượng không hợp lệ |
| `401 NOT_LOGGED_IN` | `LIST` / `ORDER` khi chưa đăng nhập |
| `403 INVALID_ACCOUNT` | `LOGIN` với tên không phải `user01`…`user32` |
| `404 PRODUCT_NOT_FOUND` | `ORDER` với mã sản phẩm không tồn tại |
| `409 INSUFFICIENT_STOCK` | `ORDER` với số lượng lớn hơn tồn kho hiện tại (kể cả khi hết hàng) |
| `503 SERVER_BUSY` | Đã đủ 32 kết nối; đóng kết nối mới |

Thứ tự kiểm tra của `ORDER`: `400` → `401` → `404` → `409`. Lỗi thì **không** thay đổi dữ liệu.

## Ví dụ

```
S: 200 OK
C: LOGIN user01
S: 200 OK
C: LIST
S: 200 OK
   P01|Mouse|100000|10
   P02|Keyboard|200000|20
   P03|Monitor|2000000|5
   END
C: ORDER P01 2
S: 200 OK 200000
C: ORDER P01 20
S: 409 INSUFFICIENT_STOCK
C: QUIT
S: 200 OK
```

## Ràng buộc (test ẩn kiểm tra đúng các điều này)
- Các thành phần của lệnh cách nhau bằng dấu cách (test không dùng nhiều dấu cách liền nhau hay tab). Tên lệnh và mã
  sản phẩm phân biệt hoa thường. Mỗi dòng tối đa 1000 byte, có thể kết thúc bằng `\r\n` (bỏ `\r` cuối dòng).
- Tên hợp lệ: đúng `user` + hai chữ số từ `01` đến `32`.
- Số lượng hợp lệ: 1–9 chữ số thập phân (không dấu, không chữ khác), **giá trị ≥ 1**, cho phép số 0 đứng đầu.
  `0`, `-1`, `1x`, chuỗi rỗng, chuỗi ≥ 10 chữ số đều là `400`. Số lượng hợp lệ nhưng lớn hơn tồn kho là `409`.
- `LOGIN` sai (`403`) không đổi trạng thái đăng nhập hiện có; `LOGIN` đúng khi đã đăng nhập chỉ đổi tài khoản.
- `QUIT` dùng được khi chưa đăng nhập. `QUIT x`, `LIST x`... (thừa thành phần) là `400`.
- Lệnh có thể bị cắt vụn từng byte, hoặc hàng chục lệnh dính nhau trong một lần gửi.
- Nhiều client có thể **cùng lúc** mua cùng một mặt hàng: tồn kho không bao giờ âm và không mất cập nhật
  (tồn kho cuối = tồn kho đầu − tổng số lượng đã bán thành công).
- Client có thể mất kết nối đột ngột (RST) sau khi đã đọc hết phản hồi; chương trình chạy với giới hạn 256 file
  descriptor, bộ chấm cho 300 lượt kết nối-ngắt liên tiếp.
- Client im lặng hoặc gửi dở lệnh không được làm treo client khác.

## Bài khởi động
- *order-engine* (xử lý lệnh, chưa có mạng): phần logic `400/401/403/404/409` và tổng tiền.
- *kv-max-n*: server TCP tối đa N client dùng chung dữ liệu.
