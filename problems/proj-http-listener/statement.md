# Dự án: hai cổng, một chương trình — cổng ứng dụng và cổng HTTP cho VNPAY

VNPAY không nói giao thức dòng của project: nó **gọi vào server bằng HTTP** hai địa chỉ — **IPN** (server-to-server, nguồn sự thật về thanh toán) và **Return URL** (trình duyệt người dùng quay về, chỉ để hiển thị).
Bài này thêm **luồng accept thứ hai** (commit #14, tiền thân là spike `ipn_ping.c`) vào server của `proj-seat-hold`. Chạy:
`./server <cổng ứng dụng> <max_clients> <hold_seconds> <log_file> <now> <cổng HTTP>` — mọi hành vi của `proj-seat-hold` giữ nguyên (cổng ứng dụng, `BOOK`, `ORDER`, hết hạn, `PUSH`).

## Cổng HTTP

Một luồng chỉ làm việc `accept`; **mỗi kết nối HTTP một luồng ngắn** (đọc, trả lời, đóng). Một client HTTP gửi từng byte, gửi dở, hoặc kết nối rồi im lặng **không được chặn** cổng HTTP của người khác hay cổng ứng dụng.

- Đọc yêu cầu tới khi gặp `\r\n\r\n` (hết header). Quá **8192 byte** mà chưa gặp → trả `431` rồi đóng. Không gửi gì quá ~5 giây thì đóng kết nối (đặt `SO_RCVTIMEO`).
- Dòng đầu: `<phương thức> <đích> HTTP/1.0` hoặc `HTTP/1.1`; sai khuôn (thiếu phần, đích không bắt đầu bằng `/`, phiên bản khác `HTTP/1.x`) → `400`. Mọi header khác bị bỏ qua. Không có thân yêu cầu.
- Đích = `<đường dẫn>[?<query>]`. **Kiểm tra đường dẫn trước phương thức:** đường dẫn không phải `/vnpay/ipn` hay `/vnpay/return` (phân biệt hoa thường, không có `/` thừa) → `404`; phương thức không phải `GET` → `405` kèm header `Allow: GET`.
- Mọi phản hồi dạng `HTTP/1.1 <mã> <lý do>\r\n` + `Content-Type: ...\r\n` + **`Content-Length: <đúng số byte của thân>`**`\r\n` + `Connection: close\r\n\r\n` + thân, rồi đóng kết nối.
- Query: các cặp `tên=giá trị` cách nhau `&`, giá trị được **giải `%XX`**.

## `GET /vnpay/ipn?ref=<order id>&code=<mã VNPAY>` (chưa có chữ ký — bài `proj-ipn` thêm)

Luôn trả HTTP `200`, `Content-Type: application/json`, thân là JSON đúng hai khóa: `{"RspCode":"<mã>","Message":"<mô tả>"}`.

| `RspCode` | Khi nào |
|---|---|
| `99` | thiếu `ref` hoặc `code`, `ref` không phải số (1–9 chữ số), `code` rỗng |
| `01` | không có đơn với `ref` |
| `02` | đơn **không còn chờ thanh toán**: đã `PAID`, `FAILED` hoặc `EXPIRED` (kể cả đơn vừa hết hạn mà luồng nền chưa quét) |
| `00` | xử lý xong: đơn đang `HOLD` được áp kết quả |

- `code=00` → đơn thành `PAID` (ghế **giữ vĩnh viễn**, đơn không còn hết hạn); `code` khác → đơn thành `FAILED` và **nhả ghế**. Cả hai đều trả `00` (VNPAY chỉ cần biết ta đã nhận).
- Đổi trạng thái đơn xong: tạo thông báo (loại `ORDER`, id dùng chung bộ đếm) và nếu chủ đơn **đang online** gửi `PUSH|ORDER|<order id>|<PAID/FAILED>|<notification id>|<nội dung>`.
  Chủ đơn offline thì không gửi gì và server không chết.
- **Idempotent**: IPN lặp cho đơn đã `PAID` trả `02`, không đẩy `PUSH` lần hai. 20 IPN đến đồng thời cho một đơn thì **đúng một** nhận `00` (kiểm tra và đổi trạng thái trong cùng một lần khóa).

## `GET /vnpay/return?ref=<order id>&code=<mã>`

Trả `200`, `text/html; charset=utf-8`, một trang ngắn có **mã đơn** và trạng thái hiện tại của đơn. **Không bao giờ đổi đơn**: trình duyệt của người dùng có thể bị giả mạo, chỉ IPN mới được cấp vé (business-rules mục 3.4, quy tắc 1).

## Log

Mỗi yêu cầu HTTP một dòng, **không ghi query string** (nó chứa mã giao dịch, số tiền, thường cả chữ ký):

```
2026-12-10T14:03:22+07:00 HTTP 127.0.0.1:53412 GET /vnpay/ipn 200
```

## Bộ chấm kiểm tra

IPN thành công, thất bại, lặp 5 lần, đến sau khi hết hạn, sau khi `FAILED`; `ref`/`code` sai kiểu; `%XX` trong query; chủ đơn offline (RST); Return URL không đổi đơn; mọi mã 400/404/405/431, `Allow`, `Content-Length`; HTTP/1.0; header 7 KB và 9 KB;
yêu cầu đến từng byte và theo mảnh có nghỉ; 20 client HTTP im lặng hoặc gửi dở; client im lặng bị đóng; log không có query; 20 IPN đồng thời một đơn; cổng ứng dụng và cổng HTTP phục vụ cùng lúc.

## Kiến thức nền

Hai điều dễ sai: (1) xử lý HTTP ngay trong luồng accept, nên một client chậm chặn cả cổng; (2) tin vào Return URL — khi đó ai gõ `…/vnpay/return?ref=1&code=00` vào trình duyệt cũng được "thanh toán miễn phí".
