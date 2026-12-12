# Dự án: `SEARCH`, `COMPARE`, `SEATMAP` — phản hồi nhiều dòng

Thêm ba lệnh tra cứu (commit #12, #13 của project) vào server của bài `proj-auth-session`. Đây là bài đầu tiên có phản hồi **nhiều dòng**: một dòng `RES|…|101` báo số dòng `n`, rồi đúng `n` dòng `ROW`.
Chạy: `./server <cổng> <max_clients> <hold_seconds> <log_file> <now>` — tham số thứ 5 `now` là **giờ hiện tại dùng để lọc chuyến bay** (giờ Unix, giây). Project thật lấy từ đồng hồ (có độ lệch `TIME_OFFSET_SECONDS` để demo);
bộ chấm truyền một giá trị cố định để kết quả không đổi theo ngày chạy. `now = 0` hoặc thiếu nghĩa là dùng đồng hồ thật. **Chỉ việc lọc chuyến bay dùng `now`**; `PING`, `HELLO` vẫn báo giờ thật.

## Dữ liệu: `flights.txt`

File nằm trong thư mục chạy; mỗi dòng một chuyến (dòng bắt đầu bằng `#` bỏ qua), các cột cách nhau bằng khoảng trắng:

```
id  hãng  số-hiệu  từ  đến  giờ-đi(unix)  số-phút  trạng-thái  ghế-phổ-thông  giá-phổ-thông  ghế-thương-gia  giá-thương-gia  ghế-đã-có-người
1   VN    VN100    HAN SGN  1797292800     125       SCHEDULED   24             2920000        12              7000000         10D,11F,1C,3F
```

- `ghế-đã-có-người`: danh sách ghế cách nhau dấu phẩy, hoặc `-`. Tên hãng: `VN` Vietnam Airlines, `VJ` Vietjet Air, `VU` Vietravel Airlines.
- **Tên ghế**: phổ thông `10A 10B 10C 10D 10E 10F 11A …` (6 ghế một hàng, bắt đầu từ hàng 10); thương gia `1A 1C 1D 1F 2A …` (4 ghế một hàng, bắt đầu từ hàng 1). Ghế thứ `k` (từ 1) của hạng thương gia là hàng `(k-1)/4 + 1`, chữ `"ACDF"[(k-1)%4]`; của hạng phổ thông là hàng `(k-1)/6 + 10`, chữ `"ABCDEF"[(k-1)%6]`.
- Số ghế trống của một hạng = tổng số ghế của hạng đó trừ các ghế đã có người.

## Lệnh

Cả ba lệnh dùng được ở `READY` và `AUTHENTICATED`; chưa `HELLO` → `304`. Thứ tự kiểm tra: trạng thái → số trường (`302`) → giá trị (`200`).

### `SEARCH|<id>|<từ>|<đến>|<ngày đi>|[ngày về]|<số khách>|<hạng>|[sắp xếp]|[hãng]` (10 trường)

Giá trị hợp lệ — sai bất kỳ điều nào nhận **`200`**:

- `từ`, `đến`: đúng **3 chữ in hoa** và khác nhau. (Mã đúng khuôn mà không có chuyến nào thì **không phải lỗi**: `n = 0`.)
- `ngày đi`, `ngày về`: `YYYY-MM-DD`, **một ngày có thật trong lịch** (`2026-02-30`, `2027-02-29`, `2100-02-29` sai; `2028-02-29` đúng). Ngày đi **không ở quá khứ** theo giờ Việt Nam (UTC+7) của `now`: hôm nay còn hợp lệ.
  Ngày về (nếu có) không trước ngày đi (bằng ngày đi vẫn được).
- `số khách`: một chữ số `1`–`9`. `hạng`: `ECONOMY` hoặc `BUSINESS`. `sắp xếp`: rỗng, `PRICE`, `DURATION` hoặc `DEPART`. `hãng`: rỗng hoặc đúng 2 chữ in hoa.

Một chuyến được trả về khi: đúng tuyến; trạng thái `SCHEDULED` hoặc `DELAYED` (`CANCELLED`, `RESCHEDULED` bị loại); **ngày đi của chuyến theo giờ Việt Nam** đúng bằng ngày tìm (23:59:59 và 00:00:00 hôm sau thuộc hai ngày khác nhau);
khởi hành **muộn nhất sau `now` + 3 giờ** (còn đúng 10800 giây thì còn bán, thiếu 1 giây thì không); đúng hãng nếu có lọc; và **còn đủ ghế trống** của hạng đã chọn cho `số khách`.

```
RES|<id>|101|OK|<n>
ROW|<id>|OUT|<flight id>|<hãng>|<tên hãng>|<số hiệu>|<từ>|<đến>|<giờ đi>|<giờ đến>|<số phút>|<hạng>|<giá một khách>|<số ghế trống>|<trạng thái>
```

`giờ đến` = giờ đi + số phút × 60. Giá và số ghế trống là của **hạng đã chọn**. Thứ tự: `PRICE` (mặc định) theo giá tăng dần, `DURATION` theo số phút tăng dần, `DEPART` theo giờ đi tăng dần;
khóa chính bằng nhau thì xếp theo giờ đi rồi theo flight id tăng dần.
Có ngày về thì sau các dòng `OUT` là các dòng `RET` (chiều ngược lại, ngày về, cùng hạng, cùng số khách), sắp xếp riêng; `n` là tổng số dòng. **Tối đa 200 dòng ROW** (cắt bớt phần cuối); `n` là số dòng thật sự gửi.

### `COMPARE|<id>|<từ>|<đến>|<ngày>|<số khách>|<hạng>` (7 trường)

Cùng điều kiện giá trị và lọc chuyến như `SEARCH`. Mỗi hãng có ít nhất một chuyến phù hợp là **một** dòng, xếp theo mã hãng tăng dần:

```
ROW|<id>|<hãng>|<tên hãng>|<số chuyến>|<giá thấp nhất>|<giá trung bình>|<số phút ngắn nhất>|<giờ đi sớm nhất>
```

Giá trung bình là số nguyên, **làm tròn xuống** (tổng giá chia số chuyến).

### `SEATMAP|<id>|<flight id>|<hạng>` (4 trường)

`flight id` không phải số (rỗng, âm, có chữ) hoặc hạng sai → `200`; không có chuyến đó trong `flights.txt` → `210` (kiểm tra **mọi** trạng thái chuyến, không lọc). Thành công: một dòng `ROW|<id>|<số ghế>|FREE` hoặc `TAKEN` cho **mọi ghế của hạng đó theo thứ tự tên ghế** (tối đa 200 dòng).

## Gửi nhiều dòng trong một lần

Toàn bộ phản hồi (`RES` + mọi `ROW`) phải đi bằng **một** lần gọi gửi (ghép vào bộ đệm rồi `send` vòng lặp trong lúc giữ `send_mutex` của kết nối) để các tin `PUSH` của luồng khác ở các bài sau **không chen vào giữa** các dòng `ROW`.
Hãy dựng sẵn cả phản hồi rồi mới gửi, đừng gửi từng dòng.

## Bộ chấm kiểm tra

So từng phản hồi với một mô hình viết độc lập: mọi tổ hợp tuyến/ngày/hạng/số khách/sắp xếp/hãng; chuyến còn đúng 3 giờ (và thiếu 1 giây); các trạng thái; hết ghế, còn 2 ghế, chuyến chỉ có hạng thương gia; ranh giới ngày theo giờ Việt Nam
(`now` = 00:30 giờ VN, nhưng vẫn là 17:30 ngày hôm trước theo UTC); ngày quá khứ, ngày sai lịch (năm nhuận), mọi giá trị sai; `COMPARE` làm tròn; `SEATMAP` 240 ghế bị cắt ở 200 dòng; tuyến có 205 chuyến;
cắt vụn từng byte; 30 yêu cầu gửi dồn; 400 truy vấn ngẫu nhiên; 20 client cùng truy vấn.

## Kiến thức nền

`n` đi **trước** các dòng `ROW` nên phải lọc xong rồi mới gửi dòng đầu; vì vậy hãy gom kết quả vào mảng trước. Chuyển ngày bằng giờ Việt Nam (cộng 25200 giây rồi chia cho 86400) là chỗ dễ sai nhất của bài này.
