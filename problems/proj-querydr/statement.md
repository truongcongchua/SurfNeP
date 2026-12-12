# Dự án: đối soát đơn VERIFYING bằng API `querydr`

Khi một đơn quá hạn mà VNPAY chưa báo kết quả (IPN không tới, hoặc người dùng đóng trình duyệt), đơn ở trạng thái **`VERIFYING`**: server **không nhả ghế** vì chưa biết người dùng đã trả tiền hay chưa
(business-rules mục 3.4, quy tắc 2). Một **luồng nền** định kỳ hỏi VNPAY bằng API `querydr` (query transaction result). Bài này là chính cái hàm đó (commit #23): một **client HTTP** phải chịu được mọi lỗi mạng.

> VNPAY thật dùng HTTPS; môi trường chấm không có TLS nên bài này nói chuyện **HTTP thường** với một server giả do bộ chấm dựng. Khi làm project thật chỉ cần thay `send`/`recv` bằng `SSL_write`/`SSL_read` sau `SSL_connect`.

Chương trình: **`./reconcile <cổng> <now>`**. `<cổng>` là cổng TCP của "VNPAY" trên `127.0.0.1`; `<now>` là giờ hiện tại (giờ Unix, bộ chấm truyền cố định). Không đọc stdin.

## Tệp `orders.txt` (trong thư mục chạy)

Mỗi dòng (dòng bắt đầu bằng `#` bỏ qua): `<id> <giờ tạo> <số tiền> <trạng thái> <giờ lỗi đầu tiên hoặc ->`. `giờ lỗi đầu tiên` là lúc lần hỏi đầu tiên trong chuỗi lỗi liên tiếp thất bại, hoặc `-` nếu chưa có lỗi nào.
**Chỉ các đơn có trạng thái đúng `VERIFYING` được hỏi** (theo thứ tự trong tệp); đơn khác không được kết nối và không được in ra.

## Một lần hỏi

**Mỗi đơn một kết nối TCP mới** tới `127.0.0.1:<cổng>`. Gửi:

```
POST /querydr HTTP/1.1
Host: 127.0.0.1
Content-Type: application/json
Content-Length: <độ dài thân>
Connection: close

{"vnp_Command":"querydr","vnp_TxnRef":"<id>-<giờ tạo>"}
```

(ngắt dòng của header là `\r\n`, hết header là một dòng trống). Đọc phản hồi: dòng trạng thái `HTTP/1.x 200 ...`, các header (**tên không phân biệt hoa thường**), dòng trống, rồi **đúng `Content-Length` byte** thân JSON phẳng.
Dữ liệu có thể đến **từng byte**, header và thân có thể tách nhau; sau thân có thể còn rác (bỏ qua). JSON có thể có khoảng trắng quanh `:` và nhiều trường khác (chỉ cần hai trường dưới đây, đều là chuỗi).

| Kết quả | Đơn trở thành |
|---|---|
| `vnp_ResponseCode` = `91` (VNPAY không có giao dịch này) | `EXPIRED` |
| `vnp_ResponseCode` = `00` và `vnp_TransactionStatus` = `00` (thành công) | `PAID` |
| `vnp_ResponseCode` = `00` và `vnp_TransactionStatus` = `01` (chưa thanh toán xong) | `EXPIRED` |
| `vnp_ResponseCode` = `00` và `vnp_TransactionStatus` = `02` (thất bại) | `FAILED` |
| mọi trường hợp khác: `vnp_ResponseCode` khác `00`/`91` (`94`, `97`, `99`...), `vnp_TransactionStatus` khác `00`/`01`/`02` (`05`, `07`...) | **lỗi** |

**Lỗi mạng / giao thức** — cũng là **lỗi**: không kết nối được, không nhận đủ phản hồi trong **3 giây tính cho cả lượt hỏi** (kết nối + gửi + nhận; không phải 3 giây cho mỗi lần `recv`), VNPAY đóng giữa chừng (header cụt, thân ít hơn `Content-Length`),
mã HTTP khác `200`, thiếu `Content-Length`, JSON hỏng hay thiếu `vnp_ResponseCode`.

## Quy tắc khi lỗi (không bao giờ nhả ghế khi chưa chắc chắn)

- Gặp lỗi thì đơn **vẫn là `VERIFYING`**. Giờ lỗi đầu tiên: nếu cột cuối là `-` thì bằng `<now>`, ngược lại **giữ nguyên** giá trị cũ.
- Nhưng nếu lỗi liên tục đã kéo dài **từ 900 giây trở lên** (`now - giờ lỗi đầu tiên ≥ 900`, tức 15 phút) thì đơn chuyển `EXPIRED` (VNPAY không trả lời thì thôi giữ ghế); giờ lỗi vẫn in như trên.
- Có **kết quả rõ ràng** (một trong bốn dòng đầu của bảng) thì xóa giờ lỗi: in `-` — dù trước đó đã lỗi quá 15 phút.
- Một đơn lỗi **không làm bỏ các đơn sau**. Không kết nối được thì đừng chết vì `SIGPIPE`, đừng treo. Chương trình luôn thoát mã `0`.

## Kết quả

Với mỗi đơn `VERIFYING` (theo thứ tự trong tệp) in một dòng lên stdout: `<id> <trạng thái mới> <giờ lỗi đầu tiên hoặc ->`, ví dụ `55 PAID -`, `7 VERIFYING 1797400000`, `3 EXPIRED 1797399100`. Không in gì khác.

## Bộ chấm kiểm tra

Server giả trả đủ mọi kết quả trong bảng; kiểm tra khuôn yêu cầu (đường dẫn, `Content-Type`, `Content-Length`, `vnp_TxnRef`); cổng đóng; đóng kết nối giữa header, giữa thân, ngay sau khi nhận yêu cầu; HTTP 500/404; JSON hỏng; HTML;
im lặng 3,6 giây (phải bỏ cuộc sau khoảng 3 giây) và trả lời sau 2,2 giây (phải chấp nhận); nhỏ giọt từng byte; tên header chữ hoa/thường; thân vài KB; quy tắc 15 phút ở các giá trị 899/900/901 giây; 40 đơn xen kẽ mọi tình huống.

## Kiến thức nền

Bài học chính: **lỗi mạng không phải là câu trả lời**. "Không liên lạc được" khác "VNPAY nói chưa trả tiền"; nhầm hai điều đó thì hoặc bán ghế đã có người trả tiền, hoặc giữ ghế mãi mãi. Hạn 3 giây phải là hạn **tuyệt đối** (dùng `poll` với thời gian còn lại),
nếu không một server nhỏ giọt từng byte sẽ giữ luồng đối soát vô hạn.
