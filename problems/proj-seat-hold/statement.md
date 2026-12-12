# Dự án: giữ ghế có thời hạn — `BOOK`, `ORDER`, luồng nền và tin `PUSH`

Đây là phần khó nhất của server: **nhiều client tranh nhau cùng ghế**, ghế chỉ được **giữ trong `hold_seconds` giây**, và hết hạn thì server phải **tự** nhả ghế và **báo cho chủ đơn** dù không ai gửi lệnh gì.
Thêm vào server của `proj-search` (giữ nguyên mọi hành vi trước). Chạy: `./server <cổng> <max_clients> <hold_seconds> <log_file> <now>`; `hold_seconds` là thời gian giữ ghế (bộ chấm dùng 1 và 2 giây; project thật 900).
`now` vẫn chỉ dùng để lọc chuyến bay (`SEARCH`, `COMPARE`, `BOOK`); **hạn giữ ghế dùng đồng hồ thật** (`time(NULL)`).

## `BOOK|<id>|<hạng>|<email>|<flight id>|<flight về>|<n>|` + `n` nhóm 5 trường — cần `AUTHENTICATED`

Mỗi nhóm hành khách: `<họ tên>|<ngày sinh>|<số giấy tờ>|<ghế chiều đi>|<ghế chiều về>`. Tổng số trường **phải đúng `7 + 5n`** (`n` từ 1 đến 9). Ở bài này **chỉ một chiều**: `flight về` và mọi `ghế chiều về` phải rỗng.

Thứ tự kiểm tra và mã lỗi:

1. Trạng thái: `304` (chưa HELLO), `305` (chưa đăng nhập). Rồi số trường: ít hơn 7 → `302`; `n` không phải `1`–`9` → `200`; tổng khác `7 + 5n` → `302`.
2. **`200`** — giá trị sai: hạng không phải `ECONOMY`/`BUSINESS`; email sai (cùng luật của `REGISTER`); `flight id` không phải số; `flight về` không rỗng; họ tên rỗng hoặc dài quá 150 byte; ngày sinh khác rỗng mà không phải ngày hợp lệ `YYYY-MM-DD`;
   số giấy tờ khác rỗng mà không phải 9–20 chữ hoặc số; ghế chọn sai khuôn (`1–2 chữ số + 1 chữ in hoa`, như `12A`); hai hành khách chọn cùng một ghế; ghế chiều về không rỗng.
3. **`210`** chuyến không có; **`211`** chuyến không đặt được (trạng thái khác `SCHEDULED`/`DELAYED`, hoặc khởi hành sớm hơn `now` + 3 giờ; đúng 3 giờ còn đặt được).
4. **`222`** người này đã có **2 đơn đang chờ** (`HOLD`). Đơn đã `EXPIRED` không tính.
5. **`220`** có ghế chọn mà: không có trong hạng của chuyến, đã có người (trong `flights.txt`) hoặc đang bị đơn khác giữ. **`221`** không đủ ghế trống cho các hành khách để trống ghế.

**Giữ nguyên tử**: kiểm tra *tất cả* ghế rồi mới ghi; thiếu một ghế thì **không giữ ghế nào** và không tạo đơn (order id không bị tiêu tốn).
Ghế để trống: sau khi xếp các ghế đã chỉ định, mỗi hành khách để trống (theo thứ tự hành khách) lấy **ghế trống đầu tiên** (theo thứ tự tên ghế) chưa bị chọn.

Thành công:

```
RES|<id>|101|OK|<n>|<mã đặt chỗ>|<order id>|<tổng tiền>|<hạn giữ ghế>
ROW|<id>|<thứ tự khách từ 1>|OUT|<flight id>|<số ghế>|<giá một khách>
```

- `mã đặt chỗ`: 6 ký tự `A–Z`/`0–9`, **khác nhau giữa các đơn**. `order id`: `1, 2, 3...` theo thứ tự tạo đơn thành công (dùng chung mọi người dùng).
- `tổng tiền` = giá một khách của hạng × `n`. `hạn giữ ghế` = giờ Unix thật lúc đặt + `hold_seconds`.
- Đơn mới có trạng thái `HOLD`. Ghế đang giữ **không còn trống** trong `SEARCH` (số ghế trống) và `SEATMAP` (`TAKEN`) — server không phân biệt "đang giữ" với "đã bán".
- Client ngắt kết nối **không** nhả ghế; ghế chỉ được nhả khi hết hạn.

## `ORDER|<id>|<order id>` — cần `AUTHENTICATED`

`RES|<id>|100|OK|<order id>|BOOKING|<trạng thái>|<số tiền>|<hạn giữ ghế>|<mã đặt chỗ>` với trạng thái `HOLD` hoặc `EXPIRED`. Không có đơn **hoặc đơn của người khác** → `223` (không lộ đơn của người khác).
`order id` không phải số → `200`; số trường khác 3 → `302`.

## Hết hạn: luồng nền và `PUSH`

Một đơn `HOLD` có `hạn giữ ghế ≤ giờ hiện tại` là **đã hết hạn**: chuyển `EXPIRED`, nhả mọi ghế của đơn, tạo một **thông báo** (`notification id = 1, 2, 3...` theo thứ tự tạo, dùng chung mọi người dùng; loại `ORDER`), và nếu chủ đơn **đang online** thì gửi

```
PUSH|ORDER|<order id>|EXPIRED|<notification id>|<nội dung>
```

- Phải có **luồng nền** quét định kỳ (≤ 100–200 ms một lần): đơn hết hạn mà không ai gửi lệnh nào vẫn phải có `PUSH` trong vòng khoảng nửa giây sau hạn.
- **Ngoài ra** `BOOK`, `ORDER`, `SEARCH`, `COMPARE`, `SEATMAP` phải thấy ngay trạng thái đã hết hạn (quét lại ở đầu lệnh) — luồng nền có thể chưa chạy tới. Việc **gửi** `PUSH` chỉ do luồng nền làm.
- Chủ đơn không còn online (ngắt kết nối, hay đã bị đá bởi `proj-auth-session`): không gửi gì và không được gửi nhầm cho kết nối khác đã dùng lại `fd`/vị trí đó.

## Quy tắc đồng bộ (đây là lý do bài này khó)

1. Một mutex bảo vệ chuyến bay, ghế đang giữ, đơn và thông báo; **kiểm tra ghế và ghi giữ ghế trong cùng một lần khóa**, nếu không hai client cùng thấy ghế trống.
2. Mỗi kết nối có `send_mutex`; **mọi lần gửi tới kết nối đó — phản hồi lẫn `PUSH` của luồng khác — đều phải qua mutex này**. Phản hồi nhiều dòng (`RES 101` + các `ROW`) phải được gửi **trong một lần giữ khóa**
   (dựng cả khối vào bộ đệm, gửi một lần) để `PUSH` **không chen vào giữa** các dòng `ROW`.
3. Không gửi qua mạng khi đang giữ mutex dữ liệu (client chậm sẽ chặn mọi người): lấy thông tin cần gửi ra, nhả khóa, rồi gửi.

## Bộ chấm kiểm tra

Đặt vé đủ mọi trường hợp lỗi và thứ tự lỗi; giữ nguyên tử; ghế tự chọn; 10 client tranh một ghế; 20 client đặt cùng một chuyến (không ghế nào bị giữ hai lần); tối đa 2 đơn chờ; hết hạn đúng giờ (đo thời gian trong khoảng nửa giây),
đúng `notification id`; chủ đơn offline; 30 đơn hết hạn cùng lúc; **tin `PUSH` không chen vào phản hồi 200 dòng**; đơn hết hạn được thấy ngay ở mọi lệnh; 500 thao tác ngẫu nhiên so với mô hình. Lượt chấm đầy đủ mất cỡ một phút vì phải chờ các đơn hết hạn.

## Ví dụ

```
C: BOOK|4|ECONOMY|hien@example.com|907||2|Nguyễn Văn An|2004-03-15|001204000123|10F||Trần Thị Bình||||
S: RES|4|101|OK|2|K7Q2MX|1|2020000|1797355803
S: ROW|4|1|OUT|907|10F|1010000
S: ROW|4|2|OUT|907|10E|1010000
   ... 2 giây sau ...
S: PUSH|ORDER|1|EXPIRED|1|Đơn 1 đã hết hạn giữ ghế
```
