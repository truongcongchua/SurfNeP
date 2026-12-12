# Dự án: phí hủy và đổi vé — `CANCEL_QUOTE`, `CHANGE_QUOTE`

Hai lệnh `CANCEL_QUOTE` và `CHANGE_QUOTE` của project (commit #27, #28) trả lời "nếu hủy/đổi vé này thì mất bao nhiêu" mà **không đổi gì**. Quyết định này phụ thuộc hạng vé, thời gian còn lại, và việc hãng có hủy/đổi chuyến hay không
(business-rules mục 4 và 5). Theo ADR-008, đây là một **hàm thuần** (không đụng mạng, không đụng database): đưa vào các con số, ra kết quả. Bài này viết đúng hàm đó, đọc/ghi qua stdin/stdout.

## Dữ liệu vào

Mỗi dòng là một yêu cầu (các trường cách nhau khoảng trắng):

```
CANCEL <hạng> <giá vé> <giây còn lại> <trạng thái chuyến> <giây trễ> <trạng thái vé>
CHANGE <hạng> <giá vé> <giây còn lại> <trạng thái chuyến> <giây trễ> <trạng thái vé> <cùng tuyến 0|1> <hạng mới> <giá vé mới>
```

- `hạng`, `hạng mới`: `ECONOMY` (phổ thông, thấp hơn) hoặc `BUSINESS` (thương gia). Giá bằng VND, số nguyên `≥ 0`.
- `giây còn lại`: số giây từ lúc yêu cầu tới giờ khởi hành (có thể âm hoặc 0: chuyến đã bay).
- `trạng thái chuyến`: `SCHEDULED`, `DELAYED`, `CANCELLED` hoặc `RESCHEDULED`; `giây trễ`: số giây trễ (số nguyên `≥ 0`, chỉ có nghĩa với `DELAYED`).
- `trạng thái vé`: một từ bất kỳ; chỉ vé **`ISSUED`** mới hủy/đổi được.
- Dòng sai khuôn (thiếu hay thừa trường, hạng lạ, trạng thái chuyến lạ, số âm hay không phải số, `cùng tuyến` khác 0/1, dòng rỗng, tên lệnh lạ hay viết thường) in `ERR 200`.

## Quy tắc

**Hãng đổi chuyến** (business-rules mục 5): chuyến `CANCELLED`, `RESCHEDULED`, hoặc `DELAYED` với `giây trễ ≥ 10800` (3 giờ). Khi đó hạn chót ở mục 4.1 **không áp dụng**, chỉ cần **còn trước giờ khởi hành** (`giây còn lại > 0`).

### `CANCEL` — in `OK <phí hoàn> <số tiền hoàn>` hoặc `ERR <mã>`

1. Vé không phải `ISSUED` → `ERR 245`.
2. Hãng đổi chuyến: `giây còn lại ≤ 0` → `ERR 241`; ngược lại `OK 0 <giá vé>` (hoàn 100%, không phí).
3. Còn lại (người dùng tự hủy): `ERR 241` nếu **dưới 3 giờ** (`< 10800`), hoặc là **phổ thông và dưới 24 giờ** (`< 86400`). Thương gia hủy được từ 3 giờ trở lên.
4. Phí: phổ thông **500000**, thương gia **300000**. Số tiền hoàn = `max(0, giá − phí)`; **phí in ra vẫn là mức nguyên** (không cắt theo giá vé): `OK 500000 0` khi giá `≤ 500000`.

### `CHANGE` — in `OK <phí đổi> <chênh lệch> <tổng phải trả>` hoặc `ERR <mã>`

Kiểm tra **theo thứ tự**:

1. Vé không phải `ISSUED` → `ERR 245`.
2. Quá hạn đổi → `ERR 242`: hãng đổi chuyến thì `giây còn lại ≤ 0`; người dùng tự đổi thì `giây còn lại < 10800` (cả hai hạng đổi được từ 3 giờ trở lên, kể cả phổ thông).
3. `cùng tuyến = 0` → `ERR 243`.
4. Hạng mới thấp hơn hạng vé (`BUSINESS` → `ECONOMY`) → `ERR 244`.
5. Hãng đổi chuyến **và cùng hạng** → `OK 0 0 0` (đổi miễn phí, không thu chênh lệch).
6. Còn lại: **phí đổi** phổ thông **350000**, thương gia **0** (theo hạng *hiện tại* của vé); hãng đổi chuyến mà **nâng hạng** thì phí 0. **Chênh lệch** = `max(0, giá mới − giá cũ)` — **giá mới thấp hơn không được hoàn**. Tổng = phí + chênh lệch.

## Bộ chấm kiểm tra

Lưới đầy đủ các mốc 0, 1, 3 giờ ± 1 giây, 24 giờ ± 1 giây cho cả hai hạng; giá vé quanh 300000 và 500000; mọi trạng thái vé; trễ 3 giờ ± 1 giây; hãng hủy/đổi lịch khi còn 1 giây và 0 giây; thứ tự lỗi của `CHANGE`;
dòng sai khuôn; 600 dòng ngẫu nhiên.

## Ví dụ

```
CANCEL ECONOMY 1250000 90000 SCHEDULED 0 ISSUED          → OK 500000 750000
CANCEL ECONOMY 1250000 50000 SCHEDULED 0 ISSUED          → ERR 241        (phổ thông còn dưới 24 giờ)
CANCEL BUSINESS 2900000 50000 SCHEDULED 0 ISSUED         → OK 300000 2600000
CHANGE ECONOMY 1250000 90000 SCHEDULED 0 ISSUED 1 ECONOMY 1500000   → OK 350000 250000 600000
CANCEL ECONOMY 1250000 1000 CANCELLED 0 ISSUED           → OK 0 1250000   (hãng hủy: hoàn 100%)
```

## Kiến thức nền

Hàm thuần có lợi hai lần: kiểm thử được hàng nghìn tổ hợp mà không cần server, và `CANCEL_QUOTE` / `CANCEL` dùng chung đúng một hàm nên số báo trước và số thực hiện sau không bao giờ lệch nhau.
Mọi lỗi thường nằm ở **mốc biên** (đúng 3 giờ, đúng 24 giờ) và ở **thứ tự** các điều kiện.
