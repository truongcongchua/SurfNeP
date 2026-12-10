# Client mua vé tự động tới khi hết vé

Phía **client** của bài `thread-stock` (kho vé dùng chung). Client không đọc bàn phím: nó tự mua vé theo từng đơn `k` vé cho tới khi server báo hết, rồi
hỏi lại server để đối chiếu số liệu và in kết quả.

```
./stock_buyer <địa chỉ IP> <cổng> <k>
```

## Giao thức của server (đã biết từ `thread-stock`, mỗi lệnh / mỗi trả lời là **một dòng** kết thúc bằng `\n`)

| Client gửi | Server trả lời |
|---|---|
| `BUY <k>` | `OK <còn>` (đã trừ `k` vé, `<còn>` là số vé còn lại) hoặc `SOLDOUT` (không đủ `k` vé, kho giữ nguyên) |
| `LEFT` | `LEFT <còn>` |
| `MINE` | `MINE <n>`: tổng số vé **kết nối này** đã mua được |
| `QUIT` | `BYE`, rồi server đóng kết nối |

## Yêu cầu

**1. Kiểm tra tham số `<k>` trước khi làm bất cứ việc gì.** Phải đúng **3 tham số**; `<k>` gồm **1 đến 4 chữ số thập phân** và giá trị `≥ 1`
(`7`, `007`, `0001`, `9999` hợp lệ; `0`, `00`, `10000`, `-1`, `+5`, `5x`, `1.5`, `0x10`, rỗng đều sai).
Sai tham số: in lý do ra `stderr`, thoát mã **1**, **chưa kết nối** tới server.

**2. Kết nối.** `inet_addr`, `connect`. Không kết nối được: in lỗi ra `stderr`, thoát mã **1**.

**3. Mua vé.** Lặp, **mỗi lần chỉ gửi một lệnh rồi chờ đủ một dòng trả lời mới gửi lệnh tiếp**:
- gửi `BUY <k>\n` (`<k>` in theo số, **không** giữ số 0 đứng đầu: tham số `007` gửi `BUY 7`);
- trả lời `OK <còn>`: đơn thứ `i` thành công, in ra **stdout** dòng `ORDER <i>: +<k> LEFT <còn>` (`i` tính từ 1), rồi mua tiếp;
- trả lời `SOLDOUT`: dừng vòng mua (không in gì cho dòng này).

**4. Đối chiếu.** Sau `SOLDOUT`, lần lượt (mỗi lệnh chờ trả lời rồi mới gửi lệnh sau): gửi `LEFT`, đọc `LEFT <l>`; gửi `MINE`, đọc `MINE <m>`; gửi `QUIT`, đọc `BYE`; `close`.

**5. Kết quả.** Gọi `o` là số đơn thành công, `t = o × k`:
- `m == t`: in một dòng `DONE orders=<o> tickets=<t> left=<l>`, thoát mã **0**;
- `m != t` (server khai số vé khác số vé client tự đếm): in dòng `MISMATCH mine=<m> expected=<t>` ra stdout, thoát mã **3**.

**6. Trả lời sai.** Một trả lời **không đúng khuôn** của lệnh vừa gửi (xem bảng dưới), hoặc server đóng kết nối / bị reset khi client còn đang chờ trả lời:
in lý do ra `stderr`, `close`, thoát mã **2**, **không gửi thêm lệnh nào**, **không in** `DONE`/`MISMATCH`. Các dòng `ORDER` đã in trước đó giữ nguyên.

| Lệnh vừa gửi | Trả lời đúng khuôn (khác đi là sai) |
|---|---|
| `BUY <k>` | `SOLDOUT`, hoặc `OK` + đúng một dấu cách + **số tự nhiên 1–9 chữ số** (không dấu, không chữ khác) |
| `LEFT` | `LEFT` + một dấu cách + số tự nhiên 1–9 chữ số |
| `MINE` | `MINE` + một dấu cách + số tự nhiên 1–9 chữ số |
| `QUIT` | đúng `BYE` |

Từ khóa phân biệt hoa thường. Mọi dòng trả lời dài hơn **255 byte** (chưa thấy `\n`) cũng là trả lời sai (client không được tràn bộ đệm).

## Ví dụ
Server có 10 vé, chạy `./stock_buyer 127.0.0.1 5000 3`:

```
(client gửi)  BUY 3        (server)  OK 7
(client gửi)  BUY 3        (server)  OK 4
(client gửi)  BUY 3        (server)  OK 1
(client gửi)  BUY 3        (server)  SOLDOUT
(client gửi)  LEFT         (server)  LEFT 1
(client gửi)  MINE         (server)  MINE 9
(client gửi)  QUIT         (server)  BYE
```

stdout của client, mã thoát `0`:

```
ORDER 1: +3 LEFT 7
ORDER 2: +3 LEFT 4
ORDER 3: +3 LEFT 1
DONE orders=3 tickets=9 left=1
```

## Ràng buộc
- `1 ≤ k ≤ 9999`. Số vé trong kho tối đa `100000`, nên một phiên có thể tới hàng nghìn đơn (`k = 1`): mỗi lượt gửi–nhận phải nhanh.
- Một trả lời có thể tới **từng mảnh** (`OK 7` rồi mới `\n`, hoặc từng byte một, hoặc sau một khoảng chậm): chỉ khi thấy `\n` mới là đủ một dòng.
- Server có thể đóng kết nối hoặc RST bất cứ lúc nào; client không được treo, không bị `SIGSEGV`.
- Mã thoát: `0` thành công, `1` tham số/kết nối, `2` trả lời sai hoặc mất kết nối, `3` đối chiếu `MINE` không khớp.

## Bộ chấm kiểm tra
Bộ chấm dựng một server kho vé giả theo đúng giao thức trên, kiểm tra **từng byte client gửi** (đúng lệnh, đúng thứ tự, không gửi trước khi nhận đủ trả lời),
so stdout và mã thoát với kết quả tính sẵn, trên các kho `S` và đơn `k` ở biên (`S = 0`, `S < k`, `S = k`, chia hết, dư, `k = 1`, `k = 9999`, `S = 100000`),
trả lời bị cắt vụn / chậm, và các trả lời hỏng. Bộ chấm chỉ xét những dòng stdout **bắt đầu bằng** `ORDER`, `DONE` hoặc `MISMATCH`
(stderr được trộn chung, nên lời báo lỗi của bạn viết thế nào cũng được). Dòng `ORDER` phải hiện ra ngay sau mỗi đơn, không đợi tới lúc thoát.

## Bẫy hay gặp
- **Coi một `recv` là một dòng.** TCP là luồng byte: `recv` có thể trả `OK 7` mà chưa có `\n`, hoặc trả nửa số (`OK 1`, rồi `0`). Gom byte cho tới khi thấy `\n`
  (đọc từng byte bằng `recv(sock, &c, 1, 0)` cũng được, vì mỗi lượt chỉ có một dòng trả lời).
- **Gửi `BUY` hai lần liền** hoặc gửi `LEFT` ngay sau `BUY` mà không chờ trả lời (pipelining): sai đặc tả.
- **Gửi tham số thô** `BUY 007` thay vì `BUY 7`.
- **`atoi(argv[3])`** nhận `5x` thành 5, nhận `abc` thành 0: hãy kiểm tra từng ký tự `'0'..'9'`.
- **Không kiểm tra trả lời:** `sscanf("%d")` cũng nhận `OK 5x`; `strncmp(line, "SOLDOUT", 7)` cũng nhận `SOLDOUTxyz`.
- **Dòng trả lời dài:** `fgets`/`recv` vào bộ đệm nhỏ rồi `strcpy` hay ghi quá cỡ gây tràn bộ đệm.
- **Đối chiếu `MINE`:** `t = o × k` phải tính bằng số vé **client** đếm được, không phải bằng `<còn>` server gửi.

## Gợi ý
- Viết hai hàm nhỏ: `read_line(sock, buf, cap)` (trả `-1` khi server đóng hoặc dòng quá dài) và `parse_uint(str, &giá_trị, tối_đa_chữ_số)` (kiểm tra từng ký tự). Mọi nhánh lỗi gọi chung một hàm `fail()` thoát mã 2.
- Ghép lệnh bằng `snprintf(cmd, sizeof cmd, "BUY %ld\n", k)` rồi **một** lần `send` đủ `strlen(cmd)` byte.
- Chạy thử với server của chính bạn: `./server 5000 10` ở một cửa sổ, `./stock_buyer 127.0.0.1 5000 3` ở cửa sổ khác. Mở thêm vài client cùng lúc để xem `thread-stock` bán đúng tổng số vé.
