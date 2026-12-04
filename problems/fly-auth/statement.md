# Đăng ký, đăng nhập và tối đa N client

Mảnh "tài khoản người dùng" của bài tập lớn đặt vé máy bay. Viết server TCP chạy bằng `./server <cổng> <N>`:
phục vụ **đồng thời** tối đa `N` client (1 ≤ N ≤ 50), mỗi kết nối là một **phiên** có trạng thái *chưa đăng nhập* /
*đã đăng nhập*. Tài khoản lưu trong tệp `accounts.txt` ở thư mục hiện hành. Chọn kỹ thuật `select()` hoặc đa luồng
(nhớ mutex); đa tiến trình không phù hợp vì các client dùng chung danh sách tài khoản.

## Tệp `accounts.txt`

Mỗi dòng một tài khoản `<user> <pass>` (cách nhau đúng một dấu cách), nạp vào bộ nhớ khi khởi động. Tệp có sẵn một vài
tài khoản; có tối đa 1000 tài khoản. Tài khoản mới đăng ký phải **được ghi nối tiếp vào cuối tệp ngay** (dòng
`<user> <pass>\n`, đã `fflush`/`fclose`), để khởi động lại server vẫn còn.

## Kết nối

- Đang có ít hơn `N` client: gửi `100 OK WELCOME`.
- Đã đủ `N` client: gửi `500 FULL` rồi đóng kết nối đó ngay (không chiếm chỗ).
- Client rời đi (`QUIT`, đóng, hoặc mất kết nối đột ngột) thì trả lại chỗ **và** đăng xuất tài khoản của phiên đó.

## Lệnh

Mỗi lệnh là một dòng `\n` (bỏ **một** `\r` cuối dòng nếu có, tối đa 1000 byte). Các thành phần cách nhau bởi **đúng một
dấu cách**. Luật `user`/`pass`: `user` gồm 1–32 ký tự `a-z`, `A-Z` hoặc `0-9`; `pass` gồm 4–32 ký tự có mã
`0x21`–`0x7E`.

**Quy ước dòng lệnh:** tên lệnh là từ đầu tiên, các từ còn lại là tham số; số tham số **đếm theo từ**. Bộ chấm
**không** gửi dòng có dấu cách thừa (đầu, cuối hoặc hai dấu cách liền nhau) nên hành vi với chúng không được kiểm tra;
bạn có thể dùng `sscanf`/`strtok` để tách (bài `fly-parse` mới là bài dạy tách chặt). Hệ quả:

- `REGISTER`/`LOGIN` thiếu hoặc thừa từ (`LOGIN a`, `REGISTER x`, `REGISTER hoa`) → `201 INVALID`.
- Dòng trống hoặc chỉ gồm dấu cách/tab (không có tên lệnh) → `999 UNKNOWN ERROR`. Chú ý `sscanf` trả về ≤ 0 trong
  trường hợp này: không được đọc biến chưa gán.
- Tên lệnh **phân biệt hoa thường** và phải khớp **toàn bộ**: `login`, `Whoami`, `LOGOUT2`, `LOGINN` → `999 UNKNOWN ERROR`.
- Lệnh có byte lạ (`< 0x20`, `0x7F`, `>= 0x80`) trong tham số của `REGISTER`/`LOGIN` → `201 INVALID`; lệnh lạ → `999`.
  Server **không được** chết hay ghi gì vào `accounts.txt`.

## Phản hồi

| Lệnh | Phản hồi |
|---|---|
| `REGISTER <user> <pass>` | đúng **2** tham số và `user`/`pass` hợp lệ theo luật trên, nếu không → `201 INVALID`; `user` đã có → `200 USERNAME IN USE`; ngược lại ghi tệp và `100 OK` (không tự đăng nhập) |
| `LOGIN <user> <pass>` | sai cú pháp → `201 INVALID`; phiên này **đã đăng nhập** → `207 ALREADY LOGGED IN`; sai tên hoặc sai mật khẩu → `203 DENIED`; đúng nhưng tài khoản đang được **một phiên khác** dùng → `207 ALREADY LOGGED IN`; ngược lại `100 OK <user>` |
| `LOGOUT` (**không** tham số) | chưa đăng nhập → `204 LOGIN FIRST`; ngược lại `100 OK` |
| `WHOAMI` (**không** tham số) | chưa đăng nhập → `204 LOGIN FIRST`; ngược lại `100 OK <user>` |
| `QUIT` | `100 OK` rồi đóng kết nối (đồng thời đăng xuất tài khoản của phiên, trả chỗ) |
| `LOGOUT`, `WHOAMI`, `QUIT` **có** tham số (`LOGOUT now`, `WHOAMI x`, `QUIT 1`) | `201 INVALID`, bất kể đã đăng nhập hay chưa. Thứ tự: kiểm tra tham số trước, chỉ khi **không** có tham số mới xét `204`/`100` ở các dòng trên |
| mọi thứ khác (tên lệnh lạ, `login`, dòng trống) | `999 UNKNOWN ERROR` |

`REGISTER` không phụ thuộc trạng thái đăng nhập (đã đăng nhập vẫn đăng ký được tài khoản khác); thứ tự kiểm tra của
`REGISTER`: cú pháp (`201`) → tên đã tồn tại (`200`) → ghi tệp + `100 OK`. Sau `100 OK` các lệnh dính phía sau `QUIT` bị bỏ.

Thứ tự kiểm tra của `LOGIN`: cú pháp → phiên đã đăng nhập → tên/mật khẩu → tài khoản đang bị dùng. Tên và mật khẩu
**phân biệt hoa thường**: `An` và `an` là hai tài khoản khác nhau, có thể cùng tồn tại. Một tài khoản chỉ được đăng nhập ở **một** phiên tại một thời điểm.

## Ví dụ (N = 2, `accounts.txt` có `an 1234`)

```
A: (kết nối)             ← 100 OK WELCOME
A: WHOAMI                ← 204 LOGIN FIRST
A: LOGIN an 12345        ← 203 DENIED
A: LOGIN an 1234         ← 100 OK an
B: (kết nối)             ← 100 OK WELCOME
B: LOGIN an 1234         ← 207 ALREADY LOGGED IN
B: REGISTER an 9999      ← 200 USERNAME IN USE
B: REGISTER binh abcd    ← 100 OK            (thêm dòng "binh abcd" vào accounts.txt)
C: (kết nối)             ← 500 FULL (bị đóng)
A: QUIT                  ← 100 OK
B: LOGIN an 1234         ← 100 OK an
```

## Ràng buộc và bộ chấm kiểm tra
- Lệnh có thể bị cắt vụn từng byte, hoặc hàng chục lệnh dính nhau trong một lần gửi (kể cả sau `QUIT`: phần sau bị bỏ).
- Nhiều client có thể **cùng lúc** `REGISTER` một tên hoặc `LOGIN` một tài khoản: chỉ đúng một người thành công.
- Lệnh bị từ chối (`201`, `200`...) **không được** ghi gì vào `accounts.txt`.
- Client có thể mất kết nối đột ngột; bộ chấm chạy 300 lượt kết nối-ngắt với giới hạn 256 file descriptor.

## Kiến thức nền
§4.3: giao thức **theo phiên** và xác thực người dùng; đọc/ghi tệp `fopen`/`fgets`/`fprintf`/`fflush` (lab07);
giới hạn số client xem `kv-max-n`; ghép dòng riêng cho từng client xem `select-line-len`.
