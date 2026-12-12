# Giữ ghế có thời hạn (chưa có mạng, thời gian cho sẵn)

Bài khởi động cho đề thi thử **Giữ ghế máy bay có thời hạn** (*mock-seat-hold-tcp*). Trong ứng dụng đặt vé máy bay, khi khách chọn ghế,
server **giữ ghế trong một khoảng thời gian** (15 phút) để khách thanh toán; không trả tiền kịp thì ghế tự trả lại cho người khác. Phần dễ sai
nhất là **logic hết hạn** — ở đúng giây nào thì ghế được coi là đã nhả, nhả trước hay sau khi xử lý lệnh. Bài này chỉ làm đúng việc đó, **không có
mạng và không đọc đồng hồ thật**: thời điểm của từng lệnh được ghi sẵn trong dữ liệu vào, nên mọi mốc biên đều thử được.

## Đầu vào, đầu ra

- Dòng đầu tiên của `stdin` là một số nguyên `T` (1 ≤ T ≤ 3600): **số giây giữ ghế**.
- Mỗi dòng sau có dạng `<t> <user> <lệnh...>`: `t` là số giây khi lệnh được gửi (**1–10 chữ số thập phân**, giá trị 0 ≤ t ≤ 9 999 999 999, cho phép số 0 đứng đầu) — các `t` hợp lệ **không bao giờ giảm** từ dòng này sang dòng sau;
  `user` là `user01`…`user32` (viết đúng cả chuỗi). Các thành phần cách nhau một dấu cách (có thể thừa dấu cách ở đầu, cuối hoặc giữa các thành phần — hãy bỏ qua; **tab không phải dấu cách**, nó chỉ là một ký tự thường nằm trong thành phần); bỏ `\n`, rồi
  bỏ đúng một `\r` cuối dòng.
- Với mỗi dòng sau dòng đầu, in **đúng một dòng** phản hồi. Không in lời chào. Hết `stdin` thì dừng.
- `user` sai, hoặc dòng thiếu lệnh (chỉ có `t` hoặc chỉ có `t user`): `400 BAD_REQUEST`.
- Dòng **không bắt đầu bằng một `t` hợp lệ** (dòng trống, `t` có chữ hay dấu, hơn 10 chữ số): `400 BAD_REQUEST`, và vì không biết "bây giờ" nên **không nhả** lượt giữ nào.

## Chuyến bay (khai báo thẳng trong chương trình)

| Chuyến | Ghế (theo đúng thứ tự này) |
|---|---|
| `VN101` | `1A 1B 1C 2A 2B 2C 3A 3B 3C` |
| `VJ202` | `1A 1B 2A 2B` |

**Tên ghế** hợp lệ về cú pháp là một chữ số `1`–`9` rồi một chữ cái in hoa `A`–`Z` (`1A`, `9Z`; còn `0A`, `1a`, `A1`, `11`, `1AB` là sai cú pháp).
Ghế đúng cú pháp nhưng không có trên chuyến đó (ví dụ `3A` trên `VJ202`, `9Z`) thì **không tồn tại**.

## Lượt giữ ghế

Mỗi lệnh `HOLD` thành công tạo một **lượt giữ** mang mã `H1`, `H2`, … (đếm chung cho mọi khách, chỉ tăng khi tạo thành công; mã lượt giữ hợp lệ
về cú pháp là `H` + 1–5 chữ số, **không** bắt đầu bằng `0`: `H1`, `H12345` đúng; `H0`, `H01`, `H123456`, `h1`, `H` sai). Lượt giữ có trạng thái:

```
HELD ──PAY──► PAID
  │
  ├─RELEASE─► (biến mất)
  └─ hết hạn ─► EXPIRED
```

- `HELD`: ghế đang bị giữ, **hết hạn tại giây `t_HOLD + T`**. Cụ thể, **trước khi xử lý mỗi dòng có thời điểm `t`**, mọi lượt giữ
  `HELD` có `t_HOLD + T ≤ t` chuyển sang `EXPIRED` và ghế được nhả. Vậy lệnh gửi ở giây `t_HOLD + T − 1` còn thấy lượt giữ, lệnh gửi ở giây
  `t_HOLD + T` thì không.
- `PAID`: đã trả tiền, ghế thuộc về khách mãi mãi (không bao giờ hết hạn).
- `EXPIRED`: vẫn còn trong `MYHOLDS` để khách biết, nhưng ghế đã nhả.
- Ghế **không có sẵn** nếu nằm trong một lượt giữ `HELD` hoặc `PAID` (của bất kỳ khách nào).

## Lệnh

| Lệnh | Phản hồi thành công |
|---|---|
| `SEATS <chuyến>` | `200 OK 1A,1B,…` — các ghế **còn sẵn** của chuyến, theo thứ tự ở bảng trên; không còn ghế nào thì `200 OK NONE` |
| `HOLD <chuyến> <ghế>[,<ghế>…]` | `200 OK H<k>` — giữ **tất cả** các ghế trong danh sách (1–4 ghế, ngăn cách bằng dấu phẩy, không trùng nhau, không phần tử rỗng); hoặc giữ hết hoặc không giữ ghế nào |
| `PAY <mã lượt giữ>` | `200 OK H<k> PAID` |
| `RELEASE <mã lượt giữ>` | `200 OK H<k>` — lượt giữ `HELD` biến mất hẳn, ghế được nhả |
| `MYHOLDS` | `200 OK H1:HELD,H3:PAID,…` — các lượt giữ **của người gửi** theo thứ tự mã, gồm `HELD`, `PAID` và `EXPIRED` (lượt đã `RELEASE` không còn); chưa có lượt nào thì `200 OK NONE` |

## Lỗi

| Phản hồi | Khi nào |
|---|---|
| `400 BAD_REQUEST` | `user` sai; lệnh không tồn tại (phân biệt hoa thường); sai số thành phần; danh sách ghế sai cú pháp (quá 4 ghế, trùng, phần tử rỗng, sai tên); mã lượt giữ sai cú pháp |
| `409 CONFLICT FLIGHT_NOT_FOUND` | `SEATS`, `HOLD` với chuyến không phải `VN101` / `VJ202` (phân biệt hoa thường) |
| `409 CONFLICT SEAT_NOT_FOUND` | `HOLD` có ít nhất một ghế không tồn tại trên chuyến |
| `409 CONFLICT TOO_MANY_HOLDS` | `HOLD` khi người gửi đã có **2 lượt `HELD`** (lượt `PAID`, `EXPIRED` không tính) |
| `409 CONFLICT SEAT_UNAVAILABLE` | `HOLD` có ít nhất một ghế đã bị giữ hoặc đã bán (không giữ ghế nào) |
| `409 CONFLICT HOLD_NOT_FOUND` | `PAY`, `RELEASE` với mã chưa tồn tại, đã `RELEASE`, hoặc là lượt giữ của khách khác |
| `409 CONFLICT ALREADY_PAID` | `PAY` hoặc `RELEASE` lượt giữ đã `PAID` |
| `409 CONFLICT HOLD_EXPIRED` | `PAY` hoặc `RELEASE` lượt giữ đã `EXPIRED` |

**Thứ tự kiểm tra**: `HOLD`: `400` → `FLIGHT_NOT_FOUND` → `SEAT_NOT_FOUND` → `TOO_MANY_HOLDS` → `SEAT_UNAVAILABLE`.
`PAY`/`RELEASE`: `400` → `HOLD_NOT_FOUND` → `ALREADY_PAID` → `HOLD_EXPIRED`. `SEATS`: `400` → `FLIGHT_NOT_FOUND`. Lỗi thì **không** thay đổi dữ liệu.

## Ví dụ

Đầu vào (`T = 10`):
```
10
100 user01 SEATS VJ202
100 user01 HOLD VJ202 1A,1B
101 user02 HOLD VJ202 1B
101 user02 HOLD VJ202 2A
105 user01 SEATS VJ202
109 user01 PAY H1
110 user01 MYHOLDS
110 user02 MYHOLDS
110 user01 PAY H1
111 user02 PAY H2
111 user02 MYHOLDS
111 user03 SEATS VJ202
112 user03 SEATS VN100
```
Đầu ra:
```
200 OK 1A,1B,2A,2B
200 OK H1
409 CONFLICT SEAT_UNAVAILABLE
200 OK H2
200 OK 2B
200 OK H1 PAID
200 OK H1:PAID
200 OK H2:HELD
409 CONFLICT ALREADY_PAID
409 CONFLICT HOLD_EXPIRED
200 OK H2:EXPIRED
200 OK 2A,2B
409 CONFLICT FLIGHT_NOT_FOUND
```
`H2` được giữ ở giây 101 nên hết hạn đúng ở giây 111: ở giây 110 còn `HELD`, ở giây 111 đã `EXPIRED` (ghế `2A` nhả, nhưng `1A`, `1B` đã `PAID`).

## Ràng buộc
- Tối đa 100 000 dòng; mỗi dòng tối đa 4000 byte; có thể kết thúc bằng `\r\n`; dòng cuối có thể không có `\n`; có thể có dòng trống (trừ dòng đầu).
  Dòng nào bắt đầu bằng `t` hợp lệ thì `t` đó không nhỏ hơn `t` hợp lệ trước nó.
- Có thể có byte lạ (mã ≥ 0x80) nhưng không có byte `0x00`.
- `t`, `T` và `t + T` vừa kiểu `long`.

## Gợi ý
Lưu mỗi lượt giữ gồm chủ, chuyến, danh sách ghế, trạng thái, `hạn = t_HOLD + T`. Viết một hàm `sweep(t)` và gọi **ngay đầu mỗi dòng**, trước khi kiểm tra bất cứ
điều gì. Viết hàm `seat_taken(chuyến, ghế)` duyệt các lượt `HELD`/`PAID` rồi dùng nó cho cả `SEATS` lẫn `HOLD`. Lời giải này sẽ gần như được dùng lại nguyên
si trong *mock-seat-hold-tcp*, chỉ thay `t` bằng đồng hồ thật.
