# Máy trạng thái đơn thanh toán (chưa có mạng)

Bài khởi động cho đề thi thử **Cổng thanh toán đơn hàng** (*mock-payment-tcp*, *mock-payment-client*). Phần khó nhất của đề đó
là **vòng đời của một đơn hàng**: ai được làm gì với đơn, đơn đi từ `PENDING` sang trạng thái cuối thế nào, và khi *cổng thanh toán*
báo kết quả hai lần thì phải xử lý ra sao. Bài này chỉ làm đúng phần đó, **chưa có mạng và chưa có đăng nhập**: mỗi dòng đầu vào
cho biết luôn *ai* gửi lệnh.

Đây cũng chính là bài toán của dự án đặt vé máy bay: ngân hàng (VNPAY) có thể báo kết quả thanh toán **nhiều lần**, và hệ thống
chỉ được ghi nhận **một lần**.

## Đầu vào, đầu ra

Mỗi dòng của `stdin` có dạng `<ai> <lệnh>`, và chương trình in **đúng một dòng** phản hồi cho mỗi dòng đầu vào (bỏ `\n`, rồi bỏ đúng một `\r` cuối
dòng). Các thành phần cách nhau bằng một dấu cách (có thể thừa dấu cách ở đầu, cuối hoặc giữa các thành phần — hãy bỏ qua; **tab không phải dấu cách**, nó chỉ là một ký tự thường nằm trong thành phần). Chương trình **không** in lời chào,
không có lệnh `QUIT`; hết `stdin` thì dừng.

`<ai>` là `bank` (cổng thanh toán) hoặc một **khách hàng** `user01`…`user32` (viết đúng cả chuỗi). `<ai>` sai, hoặc dòng chỉ có `<ai>`
mà không có lệnh, hoặc dòng trống: `400 BAD_REQUEST`.

## Đơn hàng

Đơn được đánh mã `ORD0001`, `ORD0002`, … theo thứ tự tạo (chung cho mọi khách: đơn đầu tiên của cả hệ thống là `ORD0001`), tối đa 9999
đơn. Mỗi đơn có **chủ** (khách tạo đơn), **số tiền** và **trạng thái**:

```
PENDING ──CONFIRM SUCCESS──► PAID
   │  ├────CONFIRM FAIL────► FAILED
   └────────CANCEL─────────► CANCELLED
```

Mã đơn trong lệnh phải là `ORD` + **đúng 4 chữ số** (`ORD0001`; `ORD1`, `ord0001`, `ORD00001` là sai cú pháp). `ORD0000` đúng cú pháp
nhưng không có đơn nào mang mã đó. **Số tiền** là 1–9 chữ số thập phân, giá trị ≥ 1, cho phép số 0 đứng đầu (`01000` là 1000); `0`,
`-5`, `1x`, 10 chữ số trở lên là sai cú pháp. Khi in, số tiền viết dạng thập phân chuẩn.

## Lệnh

| Lệnh | Ai được dùng | Phản hồi thành công |
|---|---|---|
| `ORDER <số tiền>` | khách | `200 OK <mã đơn>`: đơn mới, trạng thái `PENDING`, chủ là người gửi |
| `STATUS <mã>` | chủ đơn hoặc `bank` | `200 OK <mã> <trạng thái> <số tiền>` |
| `LIST` | khách | `200 OK <mã>:<trạng thái>,<mã>:<trạng thái>,…` — các đơn **của người gửi**, theo thứ tự tạo; chưa có đơn nào thì `200 OK NONE` |
| `CANCEL <mã>` | chủ đơn | `200 OK <mã> CANCELLED` (chỉ khi đang `PENDING`) |
| `CONFIRM <mã> <số tiền> <SUCCESS\|FAIL>` | chỉ `bank` | xem bên dưới |

`CONFIRM` là cổng thanh toán báo kết quả: `SUCCESS` (khách đã trả đủ) hoặc `FAIL` (thanh toán thất bại), kèm **số tiền** nó đã thu:

- Đơn đang `PENDING`, số tiền khớp: `SUCCESS` → đơn thành `PAID`, trả `200 OK <mã> PAID`; `FAIL` → đơn thành `FAILED`, trả `200 OK <mã> FAILED`.
- Đơn **đã** `PAID` mà `bank` báo lại `SUCCESS` (hoặc đã `FAILED` mà báo lại `FAIL`), số tiền khớp: không đổi gì, trả
  `200 OK <mã> PAID ALREADY` (hoặc `200 OK <mã> FAILED ALREADY`). Đây là **xác nhận lặp** — phải vô hại.
- Mọi trường hợp còn lại đơn không đổi, xem bảng lỗi.

## Lỗi

| Phản hồi | Khi nào |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại (phân biệt hoa thường); sai số thành phần; số tiền hoặc mã đơn sai cú pháp; kết quả không phải đúng `SUCCESS` hay `FAIL` |
| `401 UNAUTHORIZED FORBIDDEN` | Khách gửi `CONFIRM`; `bank` gửi `ORDER`, `LIST` hoặc `CANCEL` |
| `409 CONFLICT ORDER_NOT_FOUND` | Mã đúng cú pháp nhưng chưa có đơn đó (với `STATUS`, `CANCEL`, `CONFIRM`) |
| `409 CONFLICT NOT_YOUR_ORDER` | Khách `STATUS` hoặc `CANCEL` đơn của **khách khác** |
| `409 CONFLICT AMOUNT_MISMATCH` | `CONFIRM` với số tiền khác số tiền của đơn (đơn giữ nguyên, kể cả khi đơn đã ở trạng thái cuối) |
| `409 CONFLICT ALREADY_FINAL` | `CANCEL` đơn không còn `PENDING`; hoặc `CONFIRM` khi đơn đã ở trạng thái cuối mà **kết quả không trùng** (ví dụ `PAID` rồi nhưng báo `FAIL`; hoặc đơn `CANCELLED` với bất kỳ kết quả nào) |

**Thứ tự kiểm tra** (gặp lỗi nào trước thì trả lỗi đó): `400` → `401 FORBIDDEN` → `409 ORDER_NOT_FOUND` → `409 NOT_YOUR_ORDER` (với `STATUS`,
`CANCEL`) → `409 AMOUNT_MISMATCH` (với `CONFIRM`) → `409 ALREADY_FINAL`. Lỗi thì **không** thay đổi đơn nào.

## Ví dụ

Đầu vào:
```
user01 LIST
user01 ORDER 150000
user02 ORDER 90000
user02 STATUS ORD0001
bank CONFIRM ORD0001 150000 SUCCESS
bank CONFIRM ORD0001 150000 SUCCESS
bank CONFIRM ORD0001 150000 FAIL
bank CONFIRM ORD0002 80000 SUCCESS
user01 STATUS ORD0001
user01 LIST
user01 CANCEL ORD0001
bank ORDER 5
user99 LIST
```
Đầu ra:
```
200 OK NONE
200 OK ORD0001
200 OK ORD0002
409 CONFLICT NOT_YOUR_ORDER
200 OK ORD0001 PAID
200 OK ORD0001 PAID ALREADY
409 CONFLICT ALREADY_FINAL
409 CONFLICT AMOUNT_MISMATCH
200 OK ORD0001 PAID 150000
200 OK ORD0001:PAID
409 CONFLICT ALREADY_FINAL
401 UNAUTHORIZED FORBIDDEN
400 BAD_REQUEST
```

## Ràng buộc
- Mỗi dòng tối đa 4000 byte; có thể kết thúc bằng `\r\n`; dòng cuối có thể không có `\n`; có thể có dòng trống. Tối đa 20 000 dòng, trong đó tối đa 9999 lệnh `ORDER` thành công.
- Có thể có byte lạ (mã ≥ 0x80) nhưng không có byte `0x00`.
- Số tiền tối đa 999 999 999 (vừa `long`; không cộng dồn nên không tràn).

## Gợi ý
Viết các hàm nhỏ `parse_amount`, `parse_code`, `valid_account`, rồi một hàm `run(ai, các thành phần)` kiểm tra đúng thứ tự trên. Lời
giải này sẽ gần như được dùng lại nguyên si làm "bộ não" của server trong *mock-payment-tcp*: chỉ thêm `LOGIN`/`QUIT` và vòng `select`.
