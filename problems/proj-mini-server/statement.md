# Dự án: ghép tất cả — từ đặt vé tới vé được cấp

Bài tổng hợp: ghép các module bạn đã làm (`proj-hello-server` … `proj-notify`, `proj-http-listener`, `proj-vnpay-sign`, `proj-ipn`) thành **một server** chạy được kịch bản trong `docs/protocol.md` mục 10:
`HELLO → REGISTER/LOGIN → SEARCH → BOOK → PAY (link đã ký) → VNPAY gọi IPN có chữ ký ở cổng HTTP → PUSH|ORDER + PUSH|TICKET → ORDER báo PAID`.

Chạy: `./server <cổng ứng dụng> <max_clients> <hold_seconds> <log_file> <now> <cổng HTTP> <khóa bí mật>`. Mọi hành vi của các bài trước **giữ nguyên** (dữ liệu `flights.txt`, `tickets.txt`, tài khoản `admin`, thông báo, hết hạn đơn `HOLD`, log, cổng HTTP với `/vnpay/return`).
Phần thay đổi và phần mới:

## `PAY|<id>|<order id>` — cần đăng nhập (3 trường)

Tạo link thanh toán VNPAY cho đơn của chính người đăng nhập. Mã lỗi: `200` mã đơn không phải số; `223` không có đơn hoặc đơn của người khác; `224` đơn đã `EXPIRED`; `225` đơn ở trạng thái khác `HOLD`/`PENDING_PAYMENT` (đã `PAID`, `FAILED`).
Thành công: `RES|<id>|100|OK|<link>|<hạn giữ ghế>`, đơn `HOLD` thành **`PENDING_PAYMENT`** (không còn hết hạn tự động ở bài này). Gọi lại khi đang `PENDING_PAYMENT` trả **đúng link cũ**.

Link = hàm `vnpay_build_url` của `proj-vnpay-sign`: `https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?...`, `vnp_TmnCode = ABC12345`, `vnp_Amount = tổng tiền × 100`, `vnp_TxnRef = <order id>-<giờ tạo đơn>`, `vnp_ReturnUrl = http://localhost:<cổng HTTP>/vnpay/return`,
`vnp_IpAddr = 127.0.0.1`, `vnp_OrderInfo = Thanh toan don <order id>`, hạn = giờ tạo + `hold_seconds`, ký bằng `<khóa bí mật>`. (Gửi qua giao thức dòng thì link phải được thoát `%` → `%25`: `codec_join` đã làm.)

## `GET /vnpay/ipn?...` có chữ ký (thay IPN không ký của `proj-http-listener`)

Xử lý đúng `proj-ipn` (chữ ký `97` → đơn `01` → số tiền `04` → đã `PAID` `02` → `00`) trên **đơn thật** của server (`vnp_TxnRef = <order id>-<giờ tạo>`):

- Đơn đang chờ (`HOLD`, `PENDING_PAYMENT`) + thành công (`vnp_ResponseCode` và `vnp_TransactionStatus` đều `00`) → `PAID`; không thành công → `FAILED` **và nhả ghế**. Ghế đơn `PAID` giữ vĩnh viễn.
- Đơn `PAID`: `02`. Đơn `EXPIRED`/`FAILED` + thành công đến lần đầu: ghi nhận tiền, `refund = tổng tiền`, **không** cấp vé, đơn giữ trạng thái, `00`; lặp lại `02`.
- Chủ đơn đang online nhận, **theo thứ tự**: `PUSH|ORDER|<order id>|<PAID/FAILED>|<notification id>|<nội dung>`; khi `PAID` thì tiếp `PUSH|TICKET|<mã đặt chỗ>|<order id>|<số vé>|<notification id>` (số vé = số khách).
  Đơn `EXPIRED`/`FAILED` nhận tiền muộn: một `PUSH|ORDER` giữ trạng thái cũ, nội dung báo "đã nhận tiền, sẽ hoàn 100%". Mọi tin cũng nằm trong `NOTIFICATIONS` (loại `ORDER`, `TICKET`).
- Trạng thái đơn trong `ORDER` là `PENDING_PAYMENT`, `PAID`, `FAILED`... (đầy đủ chữ).

## Lưu ý tích hợp

Một mutex dữ liệu cho chuyến/đơn/thông báo; **không gửi qua mạng khi đang giữ nó**; mọi `PUSH` qua `send_mutex` của đúng kết nối đang giữ phiên; cổng HTTP và cổng ứng dụng chạy song song (nhiều luồng); IPN lặp và đồng thời chỉ cấp vé một lần.
SHA-512/HMAC: dùng đoạn trong đề bài `proj-ipn`.

## Bộ chấm kiểm tra

Kịch bản đầy đủ; IPN sai chữ ký/số tiền/không có đơn; `PAY` lặp, của người khác, đã `PAID`, đã hết hạn; thất bại nhả ghế; IPN muộn sau hết hạn (hoàn tiền, không vé); IPN lặp; chủ đơn offline rồi đăng nhập lại; 12 người cùng chạy trọn kịch bản.
