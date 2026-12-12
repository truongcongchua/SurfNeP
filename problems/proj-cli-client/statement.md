# Dự án: client dòng lệnh hai luồng

Client của project (commit #6): người dùng gõ lệnh **không cần gõ `request id`**, client tự đánh số từ 1 và gửi; **luồng nhận** khớp phản hồi theo `request id`; tin `PUSH` phải hiện **ngay khi tới** kể cả lúc người dùng không gõ gì.
Chạy: `./cli <địa chỉ IPv4> <cổng>`. Không kết nối được thì in lỗi ra stderr và thoát mã 1.

## Gửi

Mỗi dòng stdin: `<LỆNH> <tham số> <tham số>...` (cách nhau khoảng trắng/tab). Dòng rỗng bỏ qua (không tốn id). Client gửi `LỆNH|<id>|<tham số>|...` + LF; mỗi tham số được **thoát** (`%`, `|`, byte điều khiển → `%XX` hoa).
`id` tăng 1 sau mỗi yêu cầu, bắt đầu từ 1. **Tối đa 16 yêu cầu đang chờ phản hồi**: khi đã đủ 16, dòng tiếp theo chưa được gửi (luồng chính chờ) cho đến khi có một phản hồi về.

## Nhận và in (stdout)

Luồng nhận đọc từng dòng của server, tách trường theo `|` rồi **giải `%XX`** từng trường:

- `RES|<id>|<mã>|<text>|f1|f2...` → in `<mã> <text>` rồi mỗi trường thêm ` [f]`, ví dụ `100 OK [1.0] [1797300000] [900]`. Phản hồi được khớp theo `id` (có thể về sai thứ tự); mỗi phản hồi giải phóng một chỗ chờ.
- Nếu mã là `101`: trường đầu sau `text` là `n`; đọc tiếp đúng `n` dòng `ROW|<id>|a|b|c` và in mỗi dòng thành `  a | b | c` (hai dấu cách đầu dòng, bỏ `ROW` và `id`) **liền ngay sau dòng `101`**.
- `PUSH|<loại>|f1|f2...` → in `! <loại> f1 f2 ...` ngay lập tức.
- Dòng khác lạ thì in `? <trường đầu>`.
- Mật khẩu hay mọi tham số người dùng gõ **không bao giờ** được in lại (không tự echo dòng lệnh).

## Kết thúc

- Server đóng kết nối: in `Server da dong ket noi` rồi thoát mã 0 ngay (dù stdin còn mở).
- Hết stdin (EOF): chờ nốt các phản hồi đang chờ, tối đa 2 giây, rồi thoát mã 0 mà **không** in thông báo đóng kết nối.

## Yêu cầu kỹ thuật

Hai luồng: luồng chính `fgets(stdin)` + `send`, luồng nhận `recv` + in. Dùng mutex cho bộ đếm chờ (kèm biến điều kiện) và để mỗi khối in ra không bị xen. TCP là luồng byte: dòng/khối có thể đến từng byte, nhiều dòng một lần.

## Bộ chấm kiểm tra

Server giả: phiên mẫu; khối 101 + ROW; thoát/giải mã `%XX`; phản hồi sai thứ tự; đúng 16 yêu cầu chờ (yêu cầu thứ 17 bị giữ tới khi có phản hồi); PUSH chen giữa các lệnh; dòng trống; server đóng; EOF; phản hồi từng byte; mật khẩu không bị in.
