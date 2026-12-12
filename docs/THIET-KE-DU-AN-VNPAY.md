# Thiết kế bộ bài theo project `PRJ_Network_Programming` (nhánh `develop`)

> Trạng thái (12/12/2026): thiết kế viết lại sau khi đọc nhánh `develop` (commit `abae891`).
> **Plan giữa kỳ G1–G6: đã duyệt và đã làm xong** (xem "Ghi chú triển khai G1–G6" ở cuối tệp). **Plan project P1–P16: chưa làm, còn chờ quyết định ở mục 6.**

## 0. Project đang có gì

Đọc từ `develop` (khoảng 1.700 dòng C và 3.300 dòng tài liệu):

| Đã có code | File | Ý chính cần luyện |
|---|---|---|
| Ghép dòng từ dòng byte TCP | `common/framer.c/.h` | bộ đệm 8192, dòng tối đa 4096 tính cả LF, dòng quá dài → báo **một lần** rồi bỏ tới LF kế, bỏ CR ở server |
| Tách/ghép trường, thoát ký tự | `common/codec.c/.h` | trường ngăn `\|`, `%XX` cho `%`, `\|`, byte điều khiển; **từ chối `%00`**; tối đa 64 trường; tách trước rồi mới giải mã |
| Mã trạng thái | `common/status.h` | 100/101, 2xx nghiệp vụ, 3xx yêu cầu, 9xx hệ thống, lỗi nội bộ ≥ 1000 không bao giờ gửi |
| Server mỗi client một luồng | `server/core/net.c` | `MAX_CLIENTS` 64, client thứ 65 nhận `RES\|0\|903\|...` rồi bị đóng, `send` lặp tới hết, `malloc` fd cho luồng |
| Vòng nhận của một kết nối | `server/client.c` | recv → framer → log → codec_split → dispatch; lỗi trước khi đọc được request id thì trả id `0` |
| Chọn lệnh, trạng thái phiên | `server/core/dispatch.c` | `CONNECTED → READY → AUTHENTICATED`, mã 304/305/307 theo trạng thái hiện tại, request id 1..2147483647 không có số 0 đầu |
| Ghi log có che | `server/core/log.c` | giờ ISO `+07:00`, `fd=5 ip:port RECV/SEND`, bảng che (mật khẩu, token, link VNPAY, số giấy tờ `9+5k` của `BOOK`), chỉ che phản hồi `100`, giải `%XX` trong tên lệnh trước khi tra bảng, byte điều khiển → `?` |
| Tài khoản, phiên | `server/modules/auth/auth.c` | kiểm tra tên/email/điện thoại/mật khẩu, PBKDF2 + salt, token 128 bit hex, **một phiên mỗi tài khoản: đăng nhập nơi mới thì đẩy `PUSH\|SESSION\|KICKED` rồi `shutdown` kết nối cũ** |
| Cấu hình | `server/core/config.c` | `getenv` + `strtol`, giá trị sai → mặc định |
| Spike callback HTTP | `spikes/ipn_ping/ipn_ping.c` | đọc tới `\r\n\r\n`, 404/405, không ghi query string vào log |

| Mới có trong tài liệu, chưa có code | Nguồn |
|---|---|
| `SEARCH`, `COMPARE`, `SEATMAP` trả `101` + các dòng `ROW` | protocol.md §7.2 |
| `BOOK` giữ ghế nguyên tử (thiếu một ghế thì không giữ ghế nào), tối đa 2 đơn chờ, `ORDER`, `PAY` | §7.3, business-rules §3 |
| Luồng accept HTTP riêng (`/vnpay/ipn`, `/vnpay/return`), mỗi request một luồng | architecture §5, plan #14 |
| Luồng nền 1 giây: đơn hết hạn, `querydr`, gửi lại email | plan #19, #23 |
| `conn_send()` có `send_mutex`, bảng client online, tin `PUSH` không chen vào giữa các dòng `ROW` | plan §2, 5 quy tắc đồng bộ |
| Ký URL HMAC-SHA512, IPN idempotent, IPN đến muộn sau `EXPIRED` → hoàn tiền | plan #20, #21, business-rules §3.4 |
| Phí hủy/đổi theo hạng và giờ còn lại | business-rules §4 |
| `NOTIFICATIONS`, `NOTIFY_READ`, `ADMIN_FLIGHT` → `PUSH\|FLIGHT` | §7.5, §7.6 |
| Client: luồng chính đọc bàn phím, luồng nhận khớp phản hồi theo request id | plan #6, protocol §5.3 |
| UDP discovery (để cuối, có thể bỏ) | plan #30, ADR-012 |

## 1. Nguyên tắc

1. **Plan project dùng đúng giao thức của project** (`LỆNH|id|...`, `RES|id|mã|text|...`, `ROW`, `PUSH`, `HELLO`), đúng
   mã lỗi trong `status.h`, đúng tên trạng thái trong `schema.sql`. Lời giải các bài ghép lại gần như thành server thật.
2. **Ba bài đầu là bài kiểu "hàm"** (judge đã hỗ trợ): đề cho **nguyên file `.h` của project** (`codec.h`, `framer.h`,
   `log.h`), người học viết file `.c`. Làm xong là chép thẳng được vào project.
3. **Không cần SQLite**: dữ liệu giữ trong bộ nhớ hoặc tệp text. SQLite không phải kiến thức mạng và image chấm chưa có.
4. **TLS (HTTPS tới VNPAY, SMTP Gmail) không chấm được**; bài `querydr` dùng HTTP thường tới server giả của bộ chấm, đề
   nói rõ khi làm thật thì chèn `SSL_connect`/`SSL_read`/`SSL_write` thay `send`/`recv`.
5. **Plan giữa kỳ** theo khuôn đề thi thử (`<CODE> <STATUS> [PAYLOAD]`, 200/400/401/409/500, `user01…user32`) và chỉ
   dùng các hàm trong code mẫu của thầy; nghiệp vụ lấy từ project.
6. Dễ → khó trong từng plan; bài khởi động tách đúng một kỹ năng của bài đích, không trùng bài cũ.

## 2. Plan thi giữa kỳ — 6 bài (thi 15/12, làm trước)

Khuôn chung như mock-parking: `./server <cổng>`, tối đa 32 client (client 33 nhận `500 SERVER_ERROR SERVER_BUSY` rồi bị
đóng), không chào, mỗi dòng một lệnh, thứ tự kiểm tra lỗi ghi trong đề, không đọc/ghi tệp.

| # | id | Dạng | Độ khó | Lấy từ project | Nội dung |
|---|---|---|---|---|---|
| G1 | `order-state-engine` | stdio | dễ | trạng thái đơn §3.4, idempotent | Mỗi dòng `<user> <lệnh>`: `ORDER <tiền>`, `STATUS`, `LIST`, `CANCEL`, `CONFIRM <mã> <tiền> SUCCESS\|FAIL` (chỉ `bank`). In đúng phản hồi G2 sẽ trả. Chỉ luyện máy trạng thái, chưa có mạng |
| G2 | `mock-payment-tcp` | server ⭐ | khó | IPN: sai tiền, xác nhận lặp, chủ đơn | Thi thử 9. Như G1 qua mạng; tài khoản `bank/bank123` xác nhận từ kết nối khác. Bẫy: xác nhận lặp cùng kết quả → `200 OK <mã> PAID ALREADY`, khác kết quả → `409 CONFLICT ALREADY_FINAL`; sai tiền → `409 AMOUNT_MISMATCH`, đơn giữ nguyên; đơn **còn sau khi ngắt kết nối**; xem đơn người khác → `409 NOT_YOUR_ORDER`; khách gọi `CONFIRM` → `401 FORBIDDEN`; 32 client cùng tạo đơn không trùng mã |
| G3 | `mock-payment-client` | client ⭐ | trung bình | client hỏi trạng thái sau khi mở VNPAY (plan #29) | Thi thử 9 phần client: đọc bàn phím, gửi, in phản hồi; lệnh cục bộ `WAIT <mã> <giây>` tự gửi `STATUS` mỗi giây tới khi khác `PENDING` hoặc hết giờ |
| G4 | `seat-hold-engine` | stdio | dễ | `BOOK` nguyên tử, tối đa 2 đơn chờ, hết hạn | Mỗi dòng `<giây t> <user> <lệnh>`: `SEATMAP`, `HOLD <chuyến> <ghế,ghế,...>` (thiếu một ghế → không giữ ghế nào), `PAY`, `RELEASE`, `MYHOLDS`. Quá `T` giây thì nhả **trước** khi xử lý lệnh; mốc `t = bắt đầu + T` là đã hết hạn |
| G5 | `mock-seat-hold-tcp` | server ⭐ | khó | plan #15, #16, #19 | Thi thử 10. `./server <cổng> <T>`, 3 chuyến cố định có sơ đồ ghế (`1A..5F`). Như G4 với giờ thật (chấm với T = 2). Bẫy: nhiều client tranh cùng ghế chỉ một người được; giữ nhiều ghế mà một ghế đã có người → không giữ ghế nào (`409 SEAT_UNAVAILABLE`); quá 2 lượt giữ chưa trả → `409 TOO_MANY_PENDING`; `PAY` sau hạn → `409 HOLD_EXPIRED`; hết hạn khi không ai gửi gì (kiểm tra hạn ở timeout của `select`) |
| G6 | `mock-kick-session` | server ⭐ | trung bình | `auth.c`: một phiên mỗi tài khoản, đẩy phiên cũ | Thi thử 11 (ngắn, 60 phút). `LOGIN`, `WHOAMI`, `SAY <tin>` (gửi cho mọi người đang đăng nhập), `QUIT`. Đăng nhập tài khoản đang mở ở client khác thì client cũ nhận `200 OK KICKED` rồi **bị server đóng**, client mới đăng nhập được (ngược với `ACCOUNT_IN_USE` của các đề trước). Bẫy: client cũ đang gửi dở dòng, bị đẩy ra giữa lúc có tin `SAY`; không gửi vào socket đã đóng |

G2, G3, G5, G6 thêm vào `thu-thach-hard` và `un-nuoc-rut-n-client` như các đề thi thử trước; G3 thêm vào `client-toan-tap`.

## 3. Plan project — 15 bài (sau thi)

Phong cách: giao thức `protocol.md`, phải `HELLO|id|1|<tên>` trước, mã lỗi trong `status.h`, server chạy
`./server <cổng>` và đọc cấu hình bằng `getenv` như `config.c`. Thứ tự dưới đây là thứ tự trong plan.

### Tầng chung (`common/`) — bài kiểu hàm, nộp đúng file của project

| # | id | Độ khó | Commit | Nội dung |
|---|---|---|---|---|
| P1 | `proj-codec` | dễ | #7 | Viết `codec.c` theo `codec.h` có sẵn: `codec_split`, `codec_escape`, `codec_join`. Test: `%7C` không tách nhầm, `%00` và `%4` hỏng → `300`, 64/65 trường, ghép vừa đúng 4096 byte tính LF và quá 1 byte → `303`, byte UTF-8 giữ nguyên, hex in hoa |
| P2 | `proj-framer` | trung bình | #7 | Viết `framer.c` theo `framer.h`: dữ liệu chia ngẫu nhiên tới từng byte, nhiều dòng trong một lần feed, dòng đúng 4095 byte + LF được nhận, 4096 + LF bị báo `LINE_TOO_LONG` **đúng một lần** rồi dòng sau vẫn đọc được, `strip_cr` chỉ bỏ **một** CR ngay trước LF, `framer_feed` quá chỗ trống trả `STATUS_TRUNCATED` |
| P3 | `proj-log-redact` | trung bình | #8 | Viết `log_redact` và `log_extract_command` theo `log.h`: đúng bảng che §11, `BOOK` che `9+5k`, chỉ che phản hồi mã `100`, `LOG%49N` vẫn bị che, `%00` dừng, trường rỗng không che, không đủ chỗ → `<lệnh>\|***` (không ghi dở) |

### Server nền

| # | id | Dạng | Độ khó | Commit | Nội dung |
|---|---|---|---|---|---|
| P4 | `proj-hello-server` | server | trung bình | #5, #7 | Server đầy đủ khung `client.c` + `dispatch.c` nhưng chỉ có `HELLO`, `PING`, `QUIT`. Chấm: `RES\|1\|100\|OK\|1.0\|<giờ>\|<HOLD_SECONDS>`, sai phiên bản → `304`, lệnh trước `HELLO` → `304`, request id `0`/`01`/`2147483648` → `RES\|0\|300`, lệnh lạ `301`, sai số trường `302`, dòng quá dài `RES\|0\|303` rồi vẫn phục vụ tiếp, `HOLD_SECONDS` sai → 900, `./server <N>` client thứ N+1 nhận `RES\|0\|903\|...` rồi bị đóng, client rớt giữa dòng không làm chết server |
| P5 | `proj-log-server` | server | trung bình | #8 | P4 + ghi log vào `LOG_FILE` đúng định dạng §11: `CONNECT`/`CLOSE` có `ip:cổng`, mỗi `RECV`/`SEND` một dòng, dòng có `\|` hay `%0A` vẫn chỉ là một dòng log, không bao giờ thấy mật khẩu (bộ chấm gửi `LOGIN` dù chưa hỗ trợ: vẫn phải che), 30 client ghi đồng thời không chen dòng |
| P6 | `proj-auth-session` | server | khó | #10, #11 | `REGISTER`, `LOGIN`, `LOGOUT`, `RESUME` giữ trong bộ nhớ. Quy tắc giá trị như `auth.c`; mã 200–205, 305/307. **Một phiên mỗi tài khoản**: đăng nhập nơi mới → kết nối cũ nhận `PUSH\|SESSION\|KICKED\|...` rồi bị đóng, token cũ hết hiệu lực; `LOGOUT` hủy token; `RESUME` trả token mới. Bẫy: hai client đăng nhập cùng tài khoản cùng lúc chỉ còn một phiên; client bị đẩy ra đang chờ `recv` phải thoát được (đây là lý do `auth.c` dùng `shutdown`) |

### Tìm kiếm, giữ ghế, thông báo

| # | id | Dạng | Độ khó | Commit | Nội dung |
|---|---|---|---|---|---|
| P7 | `proj-search` | server | trung bình | #12, #13 | `SEARCH`, `COMPARE`, `SEATMAP` trên `flights.txt` (giờ hiện tại lấy từ `TIME_OFFSET_SECONDS`/tham số để chấm cố định). Định dạng `101` + `n` dòng `ROW` đúng §7.2; lỗi `200` (cùng điểm đi/đến, ngày quá khứ, ngày về trước ngày đi, số khách 0/10), chỉ chuyến `SCHEDULED/DELAYED` còn ≥ 3 giờ và đủ ghế, sắp `PRICE/DURATION/DEPART`, lọc hãng, `COMPARE` tính giá thấp nhất/trung bình (làm tròn xuống) |
| P8 | `proj-seat-hold` | server | khó | #15, #16, #19 | `BOOK` (một chiều, `n` khách, ghế chọn hoặc tự chọn ghế trống đầu tiên), `ORDER`, giữ `HOLD_SECONDS` giây. Giữ nguyên tử (220/221), tối đa 2 đơn chờ (222), luồng nền mỗi giây đổi đơn quá hạn thành `EXPIRED`, nhả ghế và gửi `PUSH\|ORDER\|<id>\|EXPIRED\|...` nếu chủ đơn đang online. Bẫy: 10 client cùng giữ một ghế chỉ một người được; `PUSH` không bao giờ chen vào giữa `RES\|..\|101` và các `ROW` của nó (quy tắc `send_mutex`) |
| P9 | `proj-notify` | server | khó | #25 | `ADMIN_FLIGHT` (chỉ admin, người thường `306`), `NOTIFICATIONS`, `NOTIFY_READ`. Người có vé (đọc từ `tickets.txt`) đang online nhận `PUSH\|FLIGHT\|...` ngay; người offline thấy trong `NOTIFICATIONS\|id\|1` khi đăng nhập lại; `NOTIFY_READ` thông báo của người khác bị từ chối. Bẫy: người nhận ngắt kết nối đúng lúc đang đẩy tin (không chết vì SIGPIPE, không gửi vào fd đã tái dùng) |

### Thanh toán VNPAY

| # | id | Dạng | Độ khó | Commit | Nội dung |
|---|---|---|---|---|---|
| P10 | `proj-http-listener` | server | trung bình | #14 | Một chương trình, **hai cổng, hai luồng accept**: cổng app (giao thức dòng, `HELLO`, `ORDER`) và cổng HTTP (`/vnpay/ipn`, `/vnpay/return`). Mỗi request HTTP một luồng ngắn: đọc tới `\r\n\r\n` (8 KB), 404/405, `Content-Length` đúng, log không có query string. IPN ở bài này chưa ký: `?ref=55&code=00` đổi đơn và chủ đơn online nhận `PUSH\|ORDER`; Return URL chỉ hiện trang, **không đổi đơn**. Bẫy: client HTTP gửi từng byte hoặc không gửi gì không làm đứng cổng app |
| P11 | `proj-vnpay-sign` | stdio | trung bình | #20 | `sign`: từ đơn và cấu hình in URL thanh toán (`vnp_Amount` = tiền × 100, `vnp_ExpireDate` = giờ tạo + `HOLD_SECONDS` theo giờ VN, tham số sắp xếp, mã hóa kiểu `urlencode` khoảng trắng thành `+`, `vnp_SecureHash` = HMAC-SHA512). `verify`: bỏ `vnp_SecureHash`/`vnp_SecureHashType` rồi kiểm tra. Kèm in link đã thoát theo §3 (`%` → `%25`) như ví dụ §10 |
| P12 | `proj-ipn` | server HTTP | khó | #21 | Xử lý IPN thật trên đơn trong bộ nhớ: thứ tự kiểm tra chữ ký `97` → đơn `01` → số tiền `04` → đã xác nhận `02` → `00`, trả JSON `{"RspCode":"..","Message":".."}`. IPN lặp 10 lần chỉ cấp vé một lần; IPN đến sau `EXPIRED`/`FAILED` → ghi nhận tiền, tạo yêu cầu hoàn 100%, không cấp vé (business-rules §3.4 quy tắc 5); `vnp_ResponseCode ≠ 00` → `FAILED` và nhả ghế |
| P13 | `proj-querydr` | client HTTP | trung bình | #23 | Hàm đối soát chạy trong luồng nền: với mỗi đơn `VERIFYING`, kết nối tới server `querydr` giả, `POST` JSON, đọc phản hồi theo `Content-Length`. `00` → `PAID`, thất bại rõ → `FAILED`, giao dịch không tồn tại → `EXPIRED`; **mọi lỗi mạng (từ chối kết nối, chậm quá 3 giây, đóng giữa chừng, JSON hỏng) giữ `VERIFYING`**; lỗi liên tục quá 15 phút (giờ đưa qua tham số) → `EXPIRED` |

### Quản lý vé và client

| # | id | Dạng | Độ khó | Commit | Nội dung |
|---|---|---|---|---|---|
| P14 | `proj-fare-rules` | stdio | trung bình | #27, #28 | Bộ tính `CANCEL_QUOTE` / `CHANGE_QUOTE` theo business-rules §4–5: mốc 24 giờ / 3 giờ theo hạng, phí 500k/300k/350k/0, hoàn không âm, không hoàn chênh lệch, đổi khác tuyến `243`, hạ hạng `244`, vé không `ISSUED` `245`, hãng hủy/trễ ≥ 3 giờ → phí 0. Hàm thuần, đúng kiểu "mức 1" của ADR-008 |
| P15 | `proj-cli-client` | client | khó | #6 | Client dòng lệnh hai luồng: luồng chính đọc lệnh người dùng (không cần gõ request id, client tự đánh số từ 1), luồng nhận khớp phản hồi theo request id, in khối `101`+`ROW` liền nhau, in `PUSH` ngay khi đến kể cả lúc người dùng đang không gõ gì; không quá 16 yêu cầu chờ; server đóng → in thông báo và thoát. Không in lại mật khẩu đã gõ (§11.1) |

### Tổng hợp (tùy chọn, làm khi xong P1–P15)

| # | id | Dạng | Độ khó | Nội dung |
|---|---|---|---|---|
| P16 | `proj-mini-server` | server | rất khó | Ghép P4–P13: `HELLO` → `REGISTER/LOGIN` → `SEARCH` → `BOOK` → `PAY` (link đã ký) → IPN có chữ ký ở cổng HTTP → `PUSH\|ORDER` + `PUSH\|TICKET` → `TICKETS`. Bộ chấm chạy cả kịch bản §10 của protocol.md cùng các ca IPN lặp/muộn và nhiều client |

**Không làm bài cho:** SMTP/TLS (#22, không chấm được TLS; bài `fly-eticket` cũ đã luyện SMTP thường), GTK (#17, #26, #29),
UDP discovery (#30, đang ở cuối danh sách cắt giảm của project). Có thể đưa *fly-eticket* cũ vào plan như bài tham khảo.

## 4. Hai plan trông như thế nào

- **`giua-ky.yaml`**, mục "Tối đa N client & thi thử": thêm G1 → G6.
- **Plan mới `du-an-ve-may-bay.yaml`** ("Project: Đặt vé máy bay — code lại từng module"), các mục theo kiến trúc:
  `common/` (P1–P3) → Server nền (P4–P6) → Tìm kiếm, giữ ghế, thông báo (P7–P9) → Thanh toán VNPAY (P10–P13) →
  Quản lý vé và client (P14–P15) → Tổng hợp (P16). Mỗi bài ghi commit tương ứng của `project-plan.md` trong phần mô tả.

Mỗi bài vẫn theo quy trình cũ: `solution.c` + `wrong/*.c` + `mutants.yaml`, selftest xanh.

## 5. Điều lệch giữa tài liệu và code của project (phát hiện khi đọc, để nhóm xem)

1. **Tên đăng nhập có `_`:** business-rules §1 cho phép `_`, nhưng `auth.c` `is_valid_username` chỉ nhận `isalnum` nên
   `hien_01` bị từ chối. Bài P6 sẽ theo bên nào?
2. `main.c` in `Usage:` ra **stdout** và dùng `atoi` (`9000abc` thành 9000), trong khi `config.c` kiểm tra kỹ bằng `strtol`.
3. protocol.md §11 nói dòng sai cú pháp thì che cả phần dữ liệu, nhưng `log_redact` không kiểm tra cú pháp (chỉ che khi
   khớp bảng). Ví dụ `LOGIN|2|hien|pw%4` vẫn bị che đúng, nhưng cần chốt hành vi để viết test P3.

## 6. Cần anh/chị quyết định

1. **Thêm `libssl-dev` vào image chấm** (đề xuất) để P11, P12, P16 dùng đúng `HMAC(EVP_sha512(), ...)` và P6 có thể dùng
   `RAND_bytes` như project. Không thêm thì đề cho sẵn `sha512.c` để nộp kèm.
2. **Thứ tự**: làm G1–G6 trước (thi 15/12), rồi P1–P16.
3. **Plan project**: tạo plan mới `du-an-ve-may-bay` (đề xuất) hay gộp vào `btl-ve-may-bay`?
4. Mục 5.1: P6 theo `auth.c` (chỉ chữ và số) hay theo business-rules (có `_`)?
5. Bỏ/gộp bài nào không (ví dụ P5 gộp vào P4, P16 bỏ).

## Ghi chú triển khai G1–G6 (12/12/2026)

| Mã | id bài | Loại | Ghi chú so với bản thiết kế |
|---|---|---|---|
| G1 | `order-state-engine` | stdio, easy | Dòng vào `<ai> <lệnh>`; `<ai>` là `bank` hoặc `user01..user32`. Không có LOGIN/QUIT. |
| G2 | `mock-payment-tcp` | server, hard (Thi thử 9) | Đúng thiết kế; thêm `CANCELLED` (đơn đã hủy không bao giờ `CONFIRM` được) và mã `FORBIDDEN` cho sai vai. |
| G3 | `mock-payment-client` | client, medium (Thi thử 9) | `WAIT ORDxxxx n` (n = 1..60): hỏi `STATUS` tối đa n+1 lần, cách nhau đúng 1 giây, chỉ in phản hồi cuối; dòng sai dạng thì là dòng thường. |
| G4 | `seat-hold-engine` | stdio, easy | Dòng đầu là `T`; mỗi dòng sau `<t> <user> <lệnh>`. Dòng không có `t` hợp lệ thì `400` và không nhả gì. |
| G5 | `mock-seat-hold-tcp` | server, hard (Thi thử 10) | `./server <cổng> <T>`; đồng hồ thật (`clock_gettime`, cấm `time()`); rời đi thì lượt `HELD` biến mất, `PAID`/`EXPIRED` còn. Bộ chấm chạy T = 3600 (mặc định), 2 và 3. |
| G6 | `mock-kick-session` | server, medium (Thi thử 11, 60 phút) | `LOGIN`, `WHOAMI`, `SAY <nội dung nguyên văn>`, `QUIT`. Đăng nhập nơi mới: chủ cũ nhận `409 CONFLICT KICKED` rồi bị đóng. `ALREADY_LOGGED_IN` và đăng nhập sai không đẩy ai ra. |

- Mô hình dùng chung: `judge/runner/suite_pay.py`, `suite_hold.py`, `suite_kick.py`. Mọi bài có `solution.c`, `mutants.yaml`, `starter.c`, `statement.md`; hai bài engine có `tests/gen.py`.
- Đã nối vào plan: `giua-ky` (83 bài), `thu-thach-hard` (29), `un-nuoc-rut-n-client` (30), `client-toan-tap` (20); gợi ý của hai bài engine nằm ở `knowledge/hints.yaml`.
- **Cách kiểm tra khi Docker Desktop hỏng**: `judge/localjudge.py` chạy chính `runner/run.py` trong WSL (user thường, không có giới hạn của container ngoài RLIMIT_NOFILE 256): `python3 judge/localjudge.py selftest -j 4 problems/<id>`.
  Kết quả cuối cùng nên chạy lại một lần bằng `python judge/judge.py selftest` khi Docker chạy được.
