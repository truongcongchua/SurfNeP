# Dự án: thông báo và quản trị chuyến bay — `ADMIN_FLIGHT`, `NOTIFICATIONS`, `PUSH|FLIGHT`

Thêm vào server của `proj-seat-hold` (giữ nguyên mọi hành vi trước; chạy với cùng tham số). Bài này gom ba thứ của project (commit #25): **quyền quản trị**, **kho thông báo** và **tin đẩy tới nhiều người cùng lúc**.

## Dữ liệu: `tickets.txt`

Mỗi dòng một vé (`#` là chú thích): `<số vé> <tên đăng nhập> <flight id> <trạng thái>`, ví dụ `7380000000001 hien01 1 ISSUED`. Chỉ vé **`ISSUED`** có hiệu lực. Tên đăng nhập có thể chưa đăng ký tài khoản nào (vé vẫn tính, nhưng không ai nhận thông báo).

## `ADMIN_FLIGHT|<id>|<flight id>|<DELAY | RESCHEDULE | CANCEL>|[giờ đi mới]|<lý do>` (6 trường)

Quản trị viên (`admin` / `Admin@12345`) báo một chuyến đổi. **Mọi lệnh bắt đầu bằng `ADMIN_`** đi qua cùng một cửa kiểm tra, theo thứ tự:

1. trạng thái: chưa `HELLO` → `304`; chưa đăng nhập → `305`;
2. **quyền**: tài khoản không phải quản trị → **`306`** (kể cả lệnh `ADMIN_` không tồn tại, kể cả sai số trường);
3. quản trị viên mà tên lệnh không có (`ADMIN_X`, `ADMIN_`) → `301` (`admin_flight` viết thường không bắt đầu bằng `ADMIN_` nên cũng là `301`);
4. số trường khác 6 → `302`;
5. giá trị → **`200`**: `flight id` không phải số; loại không phải một trong ba; `lý do` rỗng hoặc dài hơn 500 byte; `DELAY` và `RESCHEDULE` bắt buộc có `giờ đi mới` là số nguyên dương (giờ Unix);
   `CANCEL` thì `giờ đi mới` **phải rỗng**; `DELAY` phải **muộn hơn** giờ đi cũ; `RESCHEDULE` phải **khác** giờ đi cũ (được dời sớm);
6. chuyến không có → `210`; chuyến **đã hủy** thì không đổi được nữa → `211`.

Thành công: `RES|<id>|100|OK|<số vé bị ảnh hưởng>` (số vé `ISSUED` trên chuyến đó, kể cả vé của người chưa đăng ký tài khoản; chuyến không có vé → `0`). Ngoài ra:

- Chuyến đổi trạng thái: `DELAY` → `DELAYED` và đổi giờ đi; `RESCHEDULE` → `RESCHEDULED` và đổi giờ đi; `CANCEL` → `CANCELLED`. `SEARCH` thấy ngay (`RESCHEDULED`/`CANCELLED` không còn được bán, `BOOK` trả `211`).
- **Mỗi người** có ít nhất một vé `ISSUED` trên chuyến (đã đăng ký tài khoản) nhận **đúng một** thông báo, dù có nhiều vé. Thông báo được tạo theo thứ tự người đó **xuất hiện lần đầu trong `tickets.txt`**
  (nên `notification id` tăng dần theo thứ tự ấy; dùng chung bộ đếm với thông báo hết hạn đơn của `proj-seat-hold`). Loại `FLIGHT`, nội dung `Chuyến <số hiệu> <loại>: <lý do>`.
- Người đó **đang online** thì nhận ngay:

  ```
  PUSH|FLIGHT|<flight id>|<số hiệu>|<DELAY/RESCHEDULE/CANCEL>|<giờ đi cũ>|<giờ đi mới hoặc rỗng>|<notification id>|<lý do>
  ```
  `lý do` có thể chứa `|`, `%`, xuống dòng: nó được **thoát** như mọi trường khác khi gửi.
  Người offline không mất gì: thông báo nằm trong kho. Người không có vé, và chính quản trị viên (nếu không có vé), không nhận gì.

## `NOTIFICATIONS|<id>|<chỉ chưa đọc 0/1>` — cần đăng nhập

`RES|<id>|101|OK|<n>` rồi `n` dòng `ROW|<id>|<notification id>|<ORDER/FLIGHT>|<giờ tạo>|<đã đọc 0/1>|<nội dung>` — **chỉ thông báo của người đang đăng nhập**, theo `notification id` tăng dần;
`chỉ chưa đọc = 1` thì bỏ các thông báo đã đọc. Tham số khác `0`/`1` → `200`. Gửi cả khối trong một lần như `SEARCH`.

## `NOTIFY_READ|<id>|<notification id>` — cần đăng nhập

Đánh dấu đã đọc: `RES|<id>|100|OK` (gọi lại vẫn OK). Thông báo **không có hoặc của người khác** (và `id` không phải số) bị từ chối bằng `200`; không được đánh dấu hộ người khác.

## Đồng bộ

Tạo thông báo và đổi trạng thái chuyến trong một lần khóa; **gửi `PUSH` sau khi nhả khóa dữ liệu**, nhưng mỗi lần gửi tới một kết nối phải qua `send_mutex` của kết nối đó và chỉ tới đúng kết nối đang giữ phiên của người nhận
(người nhận ngắt kết nối đúng lúc đó không được làm server chết, không được gửi nhầm vào `fd` đã tái dùng). Tin `PUSH` không bao giờ chen vào giữa một phản hồi nhiều dòng.

## Bộ chấm kiểm tra

Thứ tự lỗi của lệnh `ADMIN_*`; mọi giá trị sai; ba loại sự kiện và các trường của `PUSH`; chỉ người có vé nhận; `notification id` theo thứ tự trong `tickets.txt`; người offline thấy thông báo khi đăng nhập lại;
`NOTIFY_READ` của người khác; thông báo hết hạn đơn nằm cùng kho; trạng thái chuyến hiện trong `SEARCH`; lý do có `|`, `%`, xuống dòng; người nhận vừa ngắt kết nối; 25 người cùng nhận một sự kiện; `PUSH` đến dồn dập khi người nhận đang tải phản hồi 200 dòng.
