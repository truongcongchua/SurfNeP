# Thi thử 7: Đặt lịch khám qua UDP (server)

> **Thời gian: 120 phút cho cả server (bài này) và client (bài *mock-clinic-client*).** Chỉ các test mẫu hiển thị chi tiết; các test còn lại chỉ báo đúng/sai.

Viết server **đặt lịch khám** dùng **UDP**, chạy bằng `./server <cổng>`. Bệnh nhân xem khung giờ trống, đăng nhập,
đặt và huỷ lịch. Dữ liệu khai báo thẳng trong chương trình, không đọc/ghi tệp, và trở về ban đầu mỗi khi khởi động lại.

- Bác sĩ: `D1`, `D2`, `D3`. Mỗi bác sĩ có 8 khung giờ: `08:00`, `08:30`, `09:00`, `09:30`, `10:00`, `10:30`,
  `11:00`, `11:30`. Ban đầu mọi khung đều trống.
- Bệnh nhân hợp lệ: `bn01`, `bn02`, …, `bn32` (không có mật khẩu). Mỗi bệnh nhân có **tối đa 1 lịch với mỗi bác sĩ**.

## UDP thay đổi những gì
- **Không có kết nối**: mỗi yêu cầu là **một datagram**, mỗi phản hồi là **một datagram** gửi về đúng địa chỉ
  (IP và cổng) của người gửi. Không có lời chào, không có `accept`.
- **Phiên đăng nhập gắn với địa chỉ người gửi** (IP + cổng). Hai socket khác nhau trên cùng một máy là hai phiên khác
  nhau. Server giữ **tối đa 32 phiên**; lịch khám thì gắn với **bệnh nhân** (còn nguyên sau khi phiên kết thúc).
- Nội dung datagram yêu cầu là một dòng lệnh; có thể kết thúc bằng `\n`, `\r\n` hoặc không có gì (bỏ một `\n` cuối
  rồi một `\r` cuối nếu có). Datagram phản hồi gồm một hoặc nhiều dòng, **mỗi dòng kết thúc bằng `\n`**.

## Giao thức

| Lệnh | Phản hồi thành công |
|---|---|
| `LOGIN <bệnh nhân>` | `200 OK` |
| `SLOTS <bác sĩ>` | `200 OK`, rồi mỗi khung **còn trống** một dòng (theo thứ tự giờ), rồi `END` — tất cả trong **một** datagram |
| `BOOK <bác sĩ> <HH:MM>` | `200 OK` |
| `CANCEL <bác sĩ> <HH:MM>` | `200 OK`, khung đó trống trở lại |
| `MINE` | `200 OK`, rồi mỗi lịch của bệnh nhân một dòng `bác sĩ\|giờ` (theo bác sĩ, rồi theo giờ), rồi `END` |
| `QUIT` | `200 OK`; phiên của địa chỉ này bị xoá (chưa đăng nhập vẫn trả `200 OK`) |

- `SLOTS` **không** cần đăng nhập; `BOOK`, `CANCEL`, `MINE` cần đăng nhập.
- `LOGIN`: địa chỉ đã có phiên thì chỉ đổi bệnh nhân (không tốn thêm chỗ). Địa chỉ chưa có phiên mà server đã đủ
  32 phiên thì trả `503 SERVER_BUSY`. `LOGIN` sai (`403`) không đổi phiên hiện có.

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại, datagram rỗng, sai số thành phần, giờ sai định dạng `HH:MM` |
| `401 NOT_LOGGED_IN` | `BOOK` / `CANCEL` / `MINE` khi địa chỉ chưa đăng nhập |
| `403 INVALID_ACCOUNT` | `LOGIN` với tên không phải `bn01`…`bn32` |
| `403 NOT_YOURS` | `CANCEL` khung trống hoặc khung của bệnh nhân khác |
| `404 DOCTOR_NOT_FOUND` | Mã bác sĩ không tồn tại |
| `404 SLOT_NOT_FOUND` | Giờ đúng định dạng nhưng không phải một trong 8 khung (ví dụ `08:15`, `12:00`) |
| `409 ALREADY_BOOKED` | `BOOK` khi bệnh nhân đã có lịch với bác sĩ đó |
| `409 SLOT_TAKEN` | `BOOK` khung đã có người đặt |
| `503 SERVER_BUSY` | `LOGIN` từ địa chỉ mới khi đã có 32 phiên |

Thứ tự kiểm tra của `BOOK`: `400` → `401` → `404 DOCTOR_NOT_FOUND` → `404 SLOT_NOT_FOUND` → `409 ALREADY_BOOKED` →
`409 SLOT_TAKEN`. Của `CANCEL`: `400` → `401` → `404 DOCTOR_NOT_FOUND` → `404 SLOT_NOT_FOUND` → `403 NOT_YOURS`.
Của `LOGIN`: `400` → `403` → `503`. Lỗi thì **không** thay đổi dữ liệu.

Giờ đúng định dạng là đúng 5 ký tự `HH:MM`, `H` và `M` là chữ số (`8:00`, `0800`, `08-00` là `400`).

## Ví dụ (mỗi dòng `C:` là một datagram, mỗi khối `S:` là một datagram)

```
C: SLOTS D1
S: 200 OK
   08:00
   08:30
   …
   11:30
   END
C: BOOK D1 08:30
S: 401 NOT_LOGGED_IN
C: LOGIN bn01
S: 200 OK
C: BOOK D1 08:30
S: 200 OK
C: BOOK D1 09:00
S: 409 ALREADY_BOOKED
C: BOOK D2 08:30
S: 200 OK
C: MINE
S: 200 OK
   D1|08:30
   D2|08:30
   END
C: QUIT
S: 200 OK
C: MINE
S: 401 NOT_LOGGED_IN
```

## Ràng buộc (test ẩn kiểm tra đúng các điều này)
- Các thành phần cách nhau bằng dấu cách (test không dùng nhiều dấu cách liền nhau hay tab). Tên lệnh, mã bác sĩ, tên
  bệnh nhân phân biệt hoa thường và phải khớp **cả chuỗi**. Datagram yêu cầu dài tối đa 2048 byte.
- Nhiều địa chỉ gửi xen kẽ; một client có thể gửi dồn hàng trăm datagram không chờ: phải trả lời đủ và đúng thứ tự.
- Nhiều bệnh nhân **cùng lúc** đặt một khung: đúng một người được.
- Có thể có byte lạ trong datagram; server không được dừng hay chết.

## Chỗ khác so với Thi thử 4
- UDP: không `listen/accept`, không lời chào, không lệnh bị cắt vụn; "kết nối" là **địa chỉ người gửi** do
  `recvfrom` trả về, phải tự giữ bảng phiên và tự giải phóng khi `QUIT`.
- Phản hồi nhiều dòng nằm gọn trong **một** datagram.
