# Dự án: tài khoản và phiên — `REGISTER`, `LOGIN`, `LOGOUT`, `RESUME`

Thêm module `auth` (`server/modules/auth/auth.c`) vào server của bài `proj-log-server`. Project thật lưu tài khoản trong SQLite và băm mật khẩu bằng PBKDF2;
ở bài này **giữ trong bộ nhớ** (mật khẩu so trực tiếp, không cần băm). Chạy như bài trước: `./server <cổng> <max_clients> <hold_seconds> <log_file>`.
Các lệnh `HELLO`, `PING`, `QUIT`, log và giới hạn client giữ nguyên; log vẫn che mật khẩu và (từ bài này) token của phản hồi.

## Lệnh

| Lệnh | Trạng thái cần | Số trường | Thành công |
|---|---|---|---|
| `REGISTER\|<id>\|<username>\|<email>\|<password>\|<phone>` | `READY` | 6 | `RES\|<id>\|100\|OK\|<user id>` (không tự đăng nhập) |
| `LOGIN\|<id>\|<username>\|<password>` | `READY` | 4 | `RES\|<id>\|100\|OK\|<user id>\|<username>\|<admin 0/1>\|<token>` → trạng thái `AUTHENTICATED` |
| `RESUME\|<id>\|<token>` | `READY` | 3 | như `LOGIN` (token **mới**) |
| `LOGOUT\|<id>` | `AUTHENTICATED` | 2 | `RES\|<id>\|100\|OK` → về `READY` |

Mã theo trạng thái (đúng `check_state` của project): `CONNECTED` → `304`; `READY` mà lệnh cần đăng nhập → `305`; `AUTHENTICATED` mà gọi `HELLO`, `REGISTER`, `LOGIN`, `RESUME` → `307`.
Thứ tự kiểm tra như các bài trước: trạng thái → số trường (`302`) → giá trị.

## Giá trị hợp lệ và mã lỗi của `REGISTER`

| Mã | Khi nào |
|---|---|
| `200` | `username` không phải **4–32 ký tự chỉ gồm chữ và số** (`auth.c` dùng `isalnum`; `_`, khoảng trắng, dấu tiếng Việt đều sai); email sai; điện thoại sai; mật khẩu dài hơn 128 byte hoặc có ký tự ngoài `0x21–0x7E` (khoảng trắng, dấu, byte điều khiển) |
| `204` | mật khẩu hợp lệ về ký tự nhưng ngắn hơn **8** ký tự (kể cả rỗng) |
| `201` | `username` đã có (phân biệt chữ hoa: `Hien01` và `hien01` là hai tên) |
| `202` | email đã có (**không phân biệt hoa thường**; lưu chữ thường) |

Thứ tự: `200` → `204` → `201` → `202` (trùng cả tên lẫn email thì báo `201`).

- **Email** hợp lệ: 3–254 byte, đúng một `@`, có chữ trước `@`, phần sau `@` có dấu `.` **không đứng ngay sau `@`** và **không ở cuối**, không có khoảng trắng.
- **Điện thoại**: rỗng, hoặc chữ số (dấu `+` chỉ được ở đầu), tối đa 20 ký tự.
- `user id` tăng dần theo thứ tự đăng ký thành công. **Tài khoản quản trị `admin` / `Admin@12345` có sẵn, `user id = 1`, `admin = 1`**; người đăng ký đầu tiên là `2`. Người thường `admin = 0`.
- `LOGIN` sai tên, sai mật khẩu, tên sai định dạng đều trả **`203`** (không nói rõ sai cái nào) và không đổi gì.

## Token và phiên

- **Token**: 128 bit ngẫu nhiên (`/dev/urandom`), viết thành **32 ký tự hex chữ thường**; mỗi `LOGIN`/`RESUME` thành công sinh token **mới** (khác mọi token trước).
- Token sống cho tới khi: `LOGOUT`, bị phiên khác thay thế (đăng nhập hoặc `RESUME` mới của cùng tài khoản), hoặc server khởi động lại. **Ngắt kết nối (đóng, RST, `QUIT`) không hủy token** — để `RESUME` sau khi rớt mạng
  (hết hạn sau 24 giờ cũng thuộc đặc tả, nhưng bộ chấm không kiểm thử). `RESUME` với token sai/đã hủy trả `205`.
- **Mỗi tài khoản một phiên đang mở.** `LOGIN` hoặc `RESUME` thành công ở kết nối mới trong khi tài khoản đang mở ở kết nối khác thì:
  1. kết nối cũ nhận dòng `PUSH|SESSION|KICKED|<lý do>`;
  2. rồi server **đóng kết nối cũ** (dùng `shutdown(fd, SHUT_RDWR)`: luồng đang chờ `recv` của kết nối đó sẽ trả về `0` và tự dọn dẹp);
  3. token cũ mất hiệu lực. `LOGIN` sai mật khẩu hay `RESUME` sai token **không** đá ai.
- Phiên của một tài khoản chỉ có thể gắn với **một kết nối**; kết nối ngắt thì phiên không còn gắn kết nối nào (không giữ con trỏ/`fd` cũ — `fd` có thể được tái dùng cho client khác).
- Bảng phiên dùng chung nhiều luồng: bảo vệ bằng mutex. Hai client cùng lúc `LOGIN` cùng một tài khoản thì **đúng một** phiên còn sống. Không gửi (kể cả `PUSH`) khi đang giữ khóa nào mà có thể chặn lâu: `send` tới kết nối cũ phải không chặn (`MSG_DONTWAIT`).

## Log

Như `proj-log-server`; thêm: phản hồi `100` của `LOGIN`/`RESUME` che trường 7 (token), `LOGIN`/`REGISTER` che mật khẩu. Không ghi mật khẩu hay token ở bất cứ dòng log nào (kể cả dòng bạn tự thêm cho việc đá phiên).

## Bộ chấm kiểm tra

Đăng ký/đăng nhập đủ mọi quy tắc giá trị; thứ tự lỗi; mã trạng thái 304/305/307; `RESUME` sau khi ngắt kết nối, sau `LOGOUT`, sau khi bị thay; token sai đủ kiểu; đá phiên bằng `LOGIN` và bằng `RESUME`;
đăng nhập sai không đá ai; kết nối cũ đã đóng/RST trước khi bị đá; kết nối mới nhận lại chỗ của kết nối cũ không bị đá nhầm; hai client **đua** `LOGIN` cùng tài khoản 12 lần; mười client đua `REGISTER` cùng tên/email;
30 client đăng ký song song (user id duy nhất); 300 lượt đăng nhập rồi ngắt (rò `fd`); 800 thao tác ngẫu nhiên so với mô hình.

## Ví dụ

```
C1: HELLO|1|1|cli      →  RES|1|100|OK|1.0|1797300000|900
C1: REGISTER|2|hien01|hien@example.com|matkhau123|          →  RES|2|100|OK|2
C1: LOGIN|3|hien01|matkhau123  →  RES|3|100|OK|2|hien01|0|9f2c4e1a7b3d5c6e8f0a1b2c3d4e5f60
C2: HELLO|1|1|cli2 ...  C2: LOGIN|2|hien01|matkhau123  →  RES|2|100|OK|2|hien01|0|<token mới>
C1 nhận: PUSH|SESSION|KICKED|Tài khoản đăng nhập ở nơi khác   rồi bị đóng
```

## Kiến thức nền

Giao thức không gửi token trong mỗi lệnh (như FTP, POP3): "kết nối này là của người dùng X". Đó là lý do phải nhớ chủ sở hữu của phiên và **đá** kết nối cũ khi tài khoản đăng nhập nơi khác.
Chỗ khó nhất là vòng đời: kết nối đã bị đóng không được còn nằm trong bảng phiên, nếu không `fd` bị tái dùng sẽ khiến bạn gửi `PUSH` hoặc đóng nhầm kết nối của người khác.
