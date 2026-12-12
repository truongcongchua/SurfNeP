# Dự án: khung server — `HELLO`, `PING`, `QUIT`

Đây là **bộ khung** của server trong project đặt vé máy bay (`server/main.c`, `core/net.c`, `client.c`, `core/dispatch.c`):
mỗi client một luồng, đọc dòng bằng `framer`, tách trường bằng `codec`, rồi chọn lệnh theo máy trạng thái của phiên. Ở bài này chỉ có
ba lệnh; các bài sau (`proj-log-server`, `proj-auth-session`, ...) thêm dần vào đúng khung này. Hãy dùng lại lời giải của `proj-codec` và `proj-framer`.

Chạy: `./server <cổng> [max_clients] [hold_seconds]` (project thật đọc `HOLD_SECONDS` từ biến môi trường; bộ chấm truyền bằng tham số).

## Giao thức (`docs/protocol.md`)

Mỗi bản tin là **một dòng UTF-8 kết thúc bằng LF**, các trường ngăn bằng `|`, ký tự đặc biệt thoát thành `%XX`.

```
yêu cầu : LỆNH|<id>|trường...
phản hồi: RES|<id>|<mã>|<text>|trường...
```

`id` là số nguyên `1 … 2147483647`, **không có số 0 đứng đầu**. Phản hồi mang lại đúng `id` của yêu cầu. `text` là mô tả tự chọn (bộ chấm không so).

### Máy trạng thái

`CONNECTED` —`HELLO` đúng phiên bản→ `READY`. Mỗi kết nối bắt đầu ở `CONNECTED`.

| Lệnh | Cần trạng thái | Số trường | Thành công |
|---|---|---|---|
| `HELLO\|<id>\|<phiên bản>\|<tên client>` | `CONNECTED` | 4 | `RES\|<id>\|100\|OK\|1.0\|<giờ server>\|<hold_seconds>` |
| `PING\|<id>` | `READY` | 2 | `RES\|<id>\|100\|PONG\|<giờ server>` |
| `QUIT\|<id>` | mọi trạng thái | 2 | `RES\|<id>\|100\|BYE` rồi **server đóng kết nối** |

- `<giờ server>` là giờ Unix (số giây từ 1/1/1970, UTC) lúc trả lời; `<hold_seconds>` là giá trị cấu hình (xem dưới).
- Phiên bản giao thức hiện tại là `1`: `HELLO` với giá trị khác trả `304` và **vẫn ở `CONNECTED`**.

### Mã lỗi (đúng `common/status.h`)

| Mã | Khi nào |
|---|---|
| `300` | Sai cú pháp: `%` không theo sau bởi hai chữ số hex, `%00`, thiếu `id`, `id` sai (`0`, `01`, `-1`, chữ, rỗng, `> 2147483647`), tên lệnh rỗng hoặc dài từ 16 byte |
| `301` | Lệnh không tồn tại (tên lệnh **phân biệt chữ hoa**: `ping` là lệnh lạ) |
| `302` | Sai số trường của lệnh; hoặc quá 64 trường (khi đó dùng `id` `0`) |
| `303` | Dòng quá 4096 byte tính cả LF (dùng `id` `0`) |
| `304` | Lệnh cần `HELLO` mà chưa `HELLO`; hoặc `HELLO` sai phiên bản |
| `305` | Lệnh không dùng được ở trạng thái `READY` (ở bài này: `HELLO` lần hai) |
| `903` | Server đã đủ số client tối đa (xem dưới) |

Quy tắc (phải đúng thứ tự ở `dispatch_command`):

1. Lỗi xảy ra **trước khi đọc được `id`** (dòng quá dài, `%` hỏng, quá 64 trường, thiếu `id`/`id` sai, tên lệnh rỗng hay quá dài) → phản hồi dùng **`id = 0`**: `RES|0|300|...`.
   Gồm cả `%` hỏng ở bất kỳ trường nào, kể cả trường dữ liệu.
2. Tên lệnh không có trong bảng → `301` (mang `id` thật của yêu cầu), **kể cả khi chưa `HELLO`**.
3. Với lệnh có trong bảng: kiểm tra **trạng thái trước** (`304`, `305`), rồi **số trường** (`302`), rồi giá trị (`304` sai phiên bản).
4. Lỗi 2xx/3xx **không bao giờ làm đóng kết nối**.
5. Server bỏ **một** CR ngay trước LF (để gõ tay bằng `telnet`/`nc`), nhưng không bao giờ gửi CR.

### Dòng quá dài

Dòng tối đa 4096 byte **tính cả LF** (nội dung tối đa 4095 byte). Quá dài thì gửi `RES|0|303|...` **đúng một lần** (ngay khi đã nhận đủ 4096 byte
mà chưa thấy LF, không chờ LF), bỏ mọi byte cho tới LF kế tiếp rồi đọc tiếp bình thường — đây chính là `framer` của bài `proj-framer`.

## Cấu hình và giới hạn client

- `<cổng>`: cổng TCP. `max_clients` (1 … 64, mặc định 64): số kết nối tối đa **cùng lúc**.
  Khi đã đủ, kết nối mới nhận ngay `RES|0|903|<text>` rồi bị server **đóng**; kết nối bị từ chối **không chiếm chỗ**. Chỗ được trả lại khi client QUIT, đóng hoặc bị reset.
- `hold_seconds` (mặc định `900`): một số nguyên **từ 1 đến 86400** viết thập phân. Giá trị khác (`0`, `-5`, `abc`, `12x`, `1.5`, rỗng, `86401`, quá lớn) → dùng `900`.
  Giá trị này được báo trong phản hồi `HELLO`; các bài sau dùng làm thời gian giữ ghế.

## Yêu cầu kỹ thuật

- **Mỗi client một luồng** (`pthread`), như `net.c` của project. Một client im lặng hoặc gửi dở dòng không được làm treo client khác.
- `send` với cờ `MSG_NOSIGNAL` (hoặc bỏ qua `SIGPIPE`): client ngắt đột ngột không được làm server chết. Hãy đóng mọi `fd` — bộ chấm chỉ cho 256 file descriptor và mở ngắt hàng trăm kết nối.
- Mọi phản hồi gửi bằng một lần `send` vòng lặp (gửi tới hết số byte).
- Đọc bằng `recv` tối đa `framer_free_size` byte; TCP là luồng byte: một lần `recv` có thể là nửa dòng hay nhiều dòng.

## Bộ chấm kiểm tra

Bộ chấm chạy từng kịch bản với server mới: phiên mẫu; từng mã lỗi; `id` sai theo mọi kiểu; 64 và 65 trường; dòng 4096/4097 byte, dòng 100 KB đến từng mảnh;
`%` hỏng và `%00`; CRLF; cắt vụn từng byte; 100 lệnh dính trong một `send`; tham số `hold_seconds` các kiểu; giới hạn client (3, 2, 1, 64) và trả chỗ;
client ngắt đột ngột (đóng, RST, gửi dở); 300 lượt kết nối rồi ngắt (rò `fd`); 1500 dòng ngẫu nhiên so với mô hình; 32 client xen kẽ.

## Ví dụ

```
C: HELLO|1|1|cli-0.1
S: RES|1|100|OK|1.0|1797300000|900
C: PING|2
S: RES|2|100|PONG|1797300001
C: FOO|3
S: RES|3|301|Lệnh không tồn tại
C: PING|4|x
S: RES|4|302|Sai số trường của lệnh
C: P%49NG|5
S: RES|5|100|PONG|1797300005
C: PING|%zz
S: RES|0|300|Sai cú pháp
C: QUIT|6
S: RES|6|100|BYE
```

## Kiến thức nền

Đây là phần "khung xương" mà mọi lệnh sau này cắm vào: một vòng `recv → framer → codec → dispatch`, kiểm tra theo thứ tự cố định (cú pháp → lệnh → trạng thái → số trường → giá trị)
để một lỗi chỉ có một mã. Việc đặt `id = 0` khi chưa đọc được `id` giúp client luôn biết phản hồi này không thuộc yêu cầu nào đang chờ.
