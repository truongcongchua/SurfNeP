# Plan: bài tập "Luyện debug" (bản nháp chờ duyệt)

Mục tiêu: luyện debug khi **code đã chạy nhưng kết quả sai**. Bạn nhận code server và client có cài sẵn lỗi,
tải về VS Code (WSL) để chạy và debug, rồi dán hoặc tải file đã sửa lên web. Web chấm bằng bộ test đầy đủ như bài thường.

## Trạng thái (08/12/2026)

Plan đã được duyệt. **Đã làm xong hạ tầng và cả 8 cặp (16 bài).** Cặp 1–2 làm trước để bạn thử, cặp 3–8 làm tiếp theo yêu cầu.

| Hạng mục | Trạng thái |
|---|---|
| 4 skill (systematic-debugging, gdb, sanitizers, concurrency-debugging) | Đã cài toàn cục |
| Hạ tầng: `debug:` trong meta, `/api/problems/[id]/bundle` (zip), `/api/problems/[id]/debug`, thẻ tải ở đầu đề, tab "Lỗi đã cài", nút "Mở file .c từ máy", chip "Debug" trong plan, `selftest` kiểm tra `starter.c` trượt | Xong; chưa thử bằng trình duyệt có đăng nhập |
| Cặp 1 `debug-echo-server` / `debug-echo-client` | Xong, `selftest` xanh (`--repeat 3`) |
| Cặp 2 `debug-line-server` / `debug-line-client` | Xong, `selftest` xanh (`--repeat 3`) |
| Cặp 3 `debug-auth-*` (tài khoản, tệp, kịch bản), 4 `debug-order-*` (đặt hàng đa luồng), 5 `debug-select-*`, 6 `debug-thread-*`, 7 `debug-robust-*` (PUT/GET), 8 `debug-final-*` (bãi đỗ xe, dạng đề thi) | Xong, `selftest` xanh |
| Plan `plans/luyen-debug.yaml`, thẻ kiến thức `knowledge/debug-guide.md`, gợi ý 3 bậc trong `hints.yaml` (16 bài) | Xong |

Cặp 3–8 dùng code **thật của bạn** làm nền khi có: `debug-select-*` và `debug-thread-*` là code AC của bạn (select-echo, select-stdin-relay, thread-echo, thread-client) đã sửa các lỗi tiềm ẩn, `debug-auth-server` dựng từ code bạn dán ở phiên cũ. Các bài còn lại viết theo cùng quy ước đặt tên.
Bộ test của cặp 4, 8 (order, parking), 5, 6 (select, thread), 3 (fly-auth), 7 (put-get) dùng lại bộ test của bài gốc, nên đủ 20–90 test mỗi bài; client cặp 3 và 7 có bộ test viết mới.

Khác với bản nháp ban đầu:
- Cổng gán cứng của server echo là **7777** (cổng 8000 hay bị dịch vụ khác chiếm ở máy dev).
- Cặp 2 dùng giao thức `LIST` / `GET <id>` / `QUIT`; client chỉ gửi `LIST` và đọc tới `END`.
- Công cụ trong zip: `echo_check.py`, `slow_echo.py` (cặp 1), `send_raw.py`, `slow_server.py` (cặp 2), cùng `CHAY.txt`.
- Lỗi "không kiểm tra `bind`" bị bỏ: bộ chấm không tái hiện được (cổng luôn rảnh). Thay bằng `recv < 0` thay vì `<= 0`.

Phần còn lại của tài liệu là thiết kế gốc.

---

## 1. Nguồn lỗi: bạn đã gặp gì

Tổng hợp từ khoảng 15 phiên chat cũ (01/12–08/12) và 56 bài nộp trong `data/netjudge.db`
(24 AC, 18 WA, 4 NL, 6 CE, 2 RE…).

### 1a. Lỗi bạn đã thật sự mắc (có bằng chứng)

| # | Lỗi | Gặp ở | Nhóm |
|---|---|---|---|
| 1 | Biến trạng thái (`is_first`) khai báo **trong** vòng `recv` nên bị đặt lại mỗi lần nhận | tcp-read-block | khó thấy |
| 2 | `recv(sock, buffer, …)` ghi đè phần dư thay vì `buffer + buffered_len` | tcp-read-block | khó thấy |
| 3 | Quên `buffer[buffered_len] = '\0'` nên `strchr` đọc rác của lần trước | tcp-read-block | khó thấy |
| 4 | Dòng cuối không có `\n` nên `strchr` trả `NULL` rồi bị dùng → SIGSEGV | io-sscanf-parse (RE ×2) | nguy hiểm |
| 5 | Viết ngược điều kiện `strtol`: `*end == '\0'` thay vì `!=` | mock-order-tcp | chạy sai |
| 6 | Gửi mã lỗi xong **không `continue`** nên gửi thêm phản hồi thứ hai | mock-order-tcp | khó thấy |
| 7 | Sai thứ tự kiểm tra 400 → 401 → 404 → 409 | mock-order-tcp (WA ×5) | khó thấy |
| 8 | `break` khi lỗi mà không `close` nên client treo chờ | mock-order-tcp | nguy hiểm |
| 9 | QUIT hoặc mất kết nối **không nhả** `in_use` và chỗ trống | e-commerce, fly-auth | khó thấy |
| 10 | Đặt ngoặc sai trong hàm kiểm tra tên: tên có chữ số bị từ chối | e-commerce | khó thấy |
| 11 | Nhánh `500 FULL` vẫn tạo luồng, không `close`, giảm bộ đếm chưa từng tăng | e-commerce | nguy hiểm |
| 12 | `char mes[16]` + `snprintf` cắt mất phản hồi với tên dài | e-commerce | khó thấy |
| 13 | `fscanf("%s")` không giới hạn độ dài | e-commerce | nguy hiểm |
| 14 | `sscanf("%s")` nuốt dấu cách thừa nên `LOGOUT ` (có dấu cách) vẫn được coi là hợp lệ | fly-auth (WA ×3) | khó thấy |
| 15 | Dòng rỗng: `sscanf` trả `-1`, `cmd` chưa khởi tạo vẫn đem `strcmp` | fly-auth | khó thấy |
| 16 | Truyền `&client_socket` cho luồng: race, hai luồng cùng phục vụ một fd | thread server | nguy hiểm, khó thấy |
| 17 | Xoá client khỏi danh sách liên kết mà không giữ mutex | chatroom | nguy hiểm |
| 18 | Phản hồi thiếu `\n` (`"ONLINE 1"`) | select-online-count | chạy sai |
| 19 | Gán cứng cổng 8000 | tcp-echo (NL ×2) | chạy sai |
| 20 | Không kiểm tra `bind`/`listen`, thiếu `SO_REUSEADDR` | select-two-ports, select-echo (NL) | khó thấy |
| 21 | `select` client: nhánh stdin chỉ chạy khi socket có dữ liệu | select-stdin-relay | khó thấy |
| 22 | Luồng nhận `return` thay vì `exit(0)` nên tiến trình treo khi server đóng | thread-client | khó thấy |
| 23 | Dùng `memset` hoặc `strlen` với dữ liệu nhị phân có byte `0x00` | thread-client, tcp-echo | khó thấy |
| 24 | `while (n = read(...) > 0)` sai ưu tiên toán tử | unbuffered write | chạy sai |
| 25 | `int buffered_len` so với `sizeof(...) - 1` (`size_t`): lỗi so sánh có dấu với không dấu | buffer management | khó thấy |
| 26 | `atoi` nhận cả `12abc` và `-1`; u32 bị tràn | byte-order (WA ×5) | chạy sai |
| 27 | So `END` bằng `strncmp` tiền tố nên `ENDING` cũng kết thúc; dòng 1000 byte bị cắt | tcp-read-block | khó thấy |

### 1b. Lỗi tiềm ẩn trong chính các bài bạn đã AC

Test hiện tại chưa bắt được những lỗi này, nên chúng rất hợp để làm bài debug:

- `close(EXIT_FAILURE)` thay cho `exit(EXIT_FAILURE)` (thread-client #51): `socket` lỗi mà chương trình vẫn chạy tiếp.
- `FD_SET(listener, …)` trước `FD_ZERO`; `client_list[50]` không chặn khi quá 50 client; không kiểm tra `accept == -1` (select-echo #31).
- `pthread_join` trên luồng đã `pthread_detach` (thread-client #51).
- `send` một lần, không lặp đến khi gửi đủ; không `MSG_NOSIGNAL` hoặc `SIGPIPE` ở một số bài.

### 1c. Lỗi phổ biến khác, bạn chưa gặp nhưng dễ gặp

Phần này sẽ đối chiếu thêm với các skill ở bước 0:

- Không `memset` `struct sockaddr_in`; quên `htons` hoặc `ntohs`.
- Dùng `sizeof(con trỏ)` thay cho `sizeof(mảng)` sau khi truyền buffer vào hàm.
- `strncpy` không tự thêm `'\0'`; `fgets` giữ lại `\n`; `scanf` để sót `\n`.
- `int price * qty` bị tràn (cần `long long`).
- Chưa `fflush` hoặc `fclose` log mà đã trả lời client, nên test đọc file thấy rỗng.
- Double close: fd đã đóng được hệ điều hành cấp lại cho client khác, `close` lần hai đóng nhầm kết nối của người khác.
- Rò fd khi có 300 client; quên dọn tiến trình zombie trong server `fork`.
- Trả về con trỏ tới biến cục bộ; off-by-one `buf[sizeof buf]`.

---

## 2. Bước 0: tải skill (làm sau khi bạn duyệt)

Đã tìm trên skills.sh. Đề xuất cài 4 skill sau (nguồn bên thứ ba, nên chờ bạn đồng ý mới cài):

| Skill | Lượt cài | Dùng để |
|---|---|---|
| `obra/superpowers@systematic-debugging` | 365K | Quy trình debug: tái hiện → khoanh vùng → giả thuyết → kiểm chứng. Dùng để viết mục "Cách debug" trong mỗi đề |
| `mohitmishra786/low-level-dev-skills@gdb` | 1.4K | Mẹo gdb cho cheat sheet và `launch.json` |
| `mohitmishra786/low-level-dev-skills@sanitizers` | 1.1K | ASan/UBSan/TSan: bài nào bật cờ nào |
| `mohitmishra786/low-level-dev-skills@concurrency-debugging` | 696 | Lỗi race và deadlock cho cụm đa luồng |

Lệnh cài sẽ là `npx skills add <tên> -g -y`. Trước khi dùng, tôi đọc lại nội dung từng skill.

---

## 3. Dạng bài "debug"

### 3a. Mỗi bài là một cặp server + client cùng giao thức

Giống cặp `mock-*-tcp` / `mock-*-client` hiện có:

- `debug-<tên>-server` (type `server`): starter là **server có lỗi**.
- `debug-<tên>-client` (type `client`): starter là **client có lỗi**.

Hai bài chấm riêng, mỗi bài có bộ test đầy đủ. Khi chạy ở máy, bạn dùng hai file của nhau để tái hiện lỗi.

**Hai chế độ tải về** (chọn khi bấm nút tải):

| Chế độ | Trong zip | Dùng khi |
|---|---|---|
| Một bên lỗi | file của bài đang làm có lỗi, file kia là bản đúng | Mới tập: biết chắc lỗi nằm ở phía nào |
| **Cả hai lỗi** | cả `server.c` lẫn `client.c` đều có lỗi | Giống thực tế: phải tự xác định lỗi nằm ở phía nào |

Cả hai chế độ đều khả thi mà không cần đổi bộ chấm. Mỗi bài vẫn được chấm riêng với một bên đúng do bộ chấm dựng sẵn:
nộp `server.c` vào bài `-server`, nộp `client.c` vào bài `-client`. Cặp chỉ tính là xong khi cả hai bài đều AC.

Ở chế độ cả hai lỗi, tôi cố ý cài thêm vài cặp **lỗi che nhau**: hai lỗi ở hai phía bù trừ nhau nên chạy ở máy trông như đúng.
Ví dụ: client gửi thiếu `\n`, còn server lỗi lại chấp nhận dòng thiếu `\n`. Bộ chấm so với **đề bài** chứ không so với phía bên kia,
nên sửa một phía thì lỗi ở phía còn lại lộ ra. Đây là tình huống hay gặp nhất khi làm BTL.

Mặc định: cặp 1–2 dùng chế độ một bên lỗi, cặp 3–8 dùng chế độ cả hai lỗi. Cặp nào cũng tải được theo cả hai chế độ.

### 3b. Đề bài (`statement.md`)

1. **Yêu cầu**: giao thức và hành vi đúng, viết đầy đủ như đề thường.
2. **Báo cáo lỗi** dạng ticket: "Người dùng báo: gửi chậm từng ký tự thì server trả sai…". Chỉ nêu triệu chứng, không nêu dòng.
3. **Số lỗi**: "Code có **4 lỗi**: 1 lỗi lộ ngay với ví dụ, 2 lỗi chỉ lộ khi …, 1 lỗi làm sập server."
4. **Cách tái hiện**: lệnh chạy ở máy, dùng script gửi chậm hoặc chia mảnh có trong bộ tải về.
5. Quy định: chỉ sửa lỗi, giữ nguyên cấu trúc (không bắt buộc, nhưng là mục tiêu luyện).

### 3c. Code lỗi viết theo phong cách của bạn

Tôi đã đọc các bài AC (#31 select-echo, #51 thread-client) và code bạn dán trong chat. Code lỗi sẽ dùng đúng các quy ước đó:

- Tên biến: `client_socket`, `listener`, `buffer`, `buffered_len`, `bytes_recv`, `line_start` / `line_end`, `number_of_clients`, `client_list[]`.
- Hàm: `send_str()`, `process_line()` trả `bool`, `handle_client(void *arg)` + `malloc(int)`, `pthread_mutex_t lock`, `find_account()`, `is_valid_user()`.
- Cách viết: `#define MAX_BUFFER`, `if (... == -1) { perror; exit(EXIT_FAILURE); }`, `while (1)`, `#include <stdbool.h>`, chú thích tiếng Việt không dấu hoặc có dấu như bạn hay viết.
- Chỉ dùng API trong code mẫu của thầy, theo quy định có sẵn.

### 3d. Bộ test và bảo đảm chất lượng

- `solution.c`: bản đã sửa hết lỗi, phải AC.
- `starter.c`: bản có đủ mọi lỗi, phải không AC.
- `wrong/bug1_<tên>.c` … `wrong/bugN_<tên>.c`: **mỗi file chỉ có đúng 1 lỗi**. `selftest` yêu cầu mọi file này không AC.
  Như vậy mỗi lỗi đều có ít nhất một test bắt được: sửa sót lỗi nào là bị WA, không lỗi nào "sống sót".
- `mutants.yaml` như bài thường.
- Test giữ đầy đủ các nhóm sẵn có: ví dụ trong đề, biên, gửi từng byte hoặc chia mảnh, nhiều client cùng lúc, RST, 300 client (rò fd), ngẫu nhiên so với mô hình.
- `debug.yaml` (mới): danh sách lỗi đã cài, gồm dòng, nhóm (chạy sai / khó thấy / nguy hiểm), triệu chứng, test bắt nó, cách phát hiện bằng gdb, ASan hay log, và cách sửa.
  Danh sách chỉ hiện **sau khi AC** hoặc khi bạn bấm "Xem đáp án lỗi".

### 3e. Bộ tải về cho VS Code

Máy bạn đã có WSL Ubuntu 22.04 (cùng bản với máy chấm), Remote-WSL và cpptools. Bộ tải về là một file `.zip`:

```
debug-line/
  server.c            # có lỗi, hoặc bản đúng nếu tải chế độ "một bên lỗi" từ bài client
  client.c            # có lỗi, hoặc bản đúng nếu tải chế độ "một bên lỗi" từ bài server
  accounts.txt ...    # tệp dữ liệu nếu đề cần (files/)
  tools/slow_send.py  # (chỉ khi cần) gửi từng byte hoặc chia mảnh để tái hiện lỗi ghép dòng
  tools/multi.py      # (chỉ khi cần) mở N client cùng lúc, gửi RST
  CHAY.txt            # các lệnh gcc và lệnh chạy, chép dán là dùng được
```

Không có Makefile, không có `.vscode/`: bạn tự debug bằng VS Code qua WSL như mọi khi.
`CHAY.txt` chỉ ghi lệnh cơ bản, ví dụ:

```
gcc server.c -o server
gcc client.c -o client
./server 9000
./client 127.0.0.1 9000
python3 tools/slow_send.py 127.0.0.1 9000 "LIST"   # nếu bài có tool
```

Bài đa luồng ghi thêm `-pthread` vào lệnh gcc.

Bộ tải về **không** kèm `solution.c` hay `debug.yaml`.

---

## 4. Thay đổi trên web

1. **Nút "Tải bộ debug (.zip)"** ở trang bài có `debug:` trong `meta.yaml`. API mới `GET /api/problems/[id]/bundle` tạo zip (thêm thư viện nhỏ `fflate`).
2. **Nút "Mở file .c"** trong khung code của mọi bài: chọn file ở máy, nội dung nạp vào editor rồi nộp như thường. Dán code vẫn dùng như cũ.
3. **Nhãn "Debug"** và dòng "N lỗi" trên danh sách bài.
4. **Tab "Các lỗi đã cài"**: hiện `debug.yaml` sau khi AC, hoặc khi bấm "Xem đáp án lỗi" (có hỏi xác nhận).
5. **Study plan mới** `plans/luyen-debug.yaml` ("Luyện debug").
6. **Cheat sheet** `knowledge/debug-guide.md`: quy trình debug, gdb (`break`, `watch`, `info threads`, `thread apply all bt`, `set follow-fork-mode`), ASan/TSan, `strace -f`, `ss -tnp`, cách đọc log "Diễn biến" của bộ chấm.

`meta.yaml` thêm:

```yaml
debug: {bugs: 4, pair: debug-line-client, bundle: [server.c, client.c]}
```

---

## 5. Danh sách bài (8 cặp = 16 bài)

Mỗi cặp 3–6 lỗi, từ dễ đến khó. Số trong ngoặc là mã lỗi ở mục 1.

| Cặp | Giao thức | Lỗi phía server | Lỗi phía client |
|---|---|---|---|
| 1. `debug-echo` (dễ) | Echo từng dòng | cổng gán cứng (19), `accept` ngoài vòng lặp, `strlen` với dữ liệu nhị phân (23), không kiểm tra `bind` (20) | `close(EXIT_FAILURE)` (1b), `send` một lần, quên `\n` (18) |
| 2. `debug-line` | `LIST` → nhiều dòng tới `END` | thiếu `\0` (3), `strchr` NULL ở dòng cuối (4) | `is_first` trong vòng (1), `recv` ghi đè (2), `END` tiền tố (27), cắt dòng 1000 byte |
| 3. `debug-auth` | REGISTER / LOGIN / LOGOUT | `cmd` chưa khởi tạo (15), dấu cách thừa (14), ngoặc sai (10), `mes[16]` (12), `fscanf %s` (13) | dòng rỗng, `fgets` giữ `\n`, thiếu `\r` |
| 4. `debug-order` | Đặt hàng, mã 400 / 401 / 404 / 409 | ngược `strtol` (5), thiếu `continue` (6), sai thứ tự (7), `price*qty` tràn `int`, `atoi` (26) | so mã bằng `strncmp` sai độ dài, in thiếu dòng, `break` sớm |
| 5. `debug-select` | Đếm online + echo bằng `select` | `FD_SET` trước `FD_ZERO`, `client_list[50]` tràn, xoá không `i--`, không kiểm tra `accept` (1b) | nhánh stdin lồng trong nhánh socket (21), `max_fd` sai |
| 6. `debug-thread` | Đăng nhập, giới hạn N, đa luồng | `&client_socket` (16), không nhả `in_use` (9), nhánh FULL (11), bộ đếm không mutex | luồng nhận `return` thay cho `exit` (22), `memset`/`strlen` nhị phân (23), `pthread_join` luồng đã detach (1b) |
| 7. `debug-robust` (nguy hiểm) | Kho key-value | thiếu SIGPIPE, `break` không `close` (8), double close (fd bị cấp lại), rò fd ở 300 client, `send` không lặp | `read` sai ưu tiên (24), so `int` với `size_t` (25) |
| 8. `debug-final` (thi thử) | Bãi đỗ xe (giống mock-parking) | 6 lỗi trộn từ các cặp trước, ẩn chi tiết test | 4 lỗi trộn |

---

## 6. Thứ tự làm

1. Cài 4 skill (mục 2), đọc và bổ sung mục 1c.
2. Hạ tầng: `debug:` trong meta, sinh zip, nút tải và mở file, tab "Các lỗi đã cài", `selftest` kiểm tra `starter.c` + `wrong/bug*.c` không AC.
3. Làm **cặp 1 và 2** trước, `selftest` xanh, rồi **dừng để bạn thử**: tải zip, F5 trong VS Code, nộp. Chỉnh theo góp ý của bạn.
4. Làm cặp 3–8, mỗi cặp `selftest` xanh.
5. Thêm plan `luyen-debug.yaml`, cheat sheet `debug-guide.md`, gợi ý 3 tầng trong `hints.yaml`.
6. `next build` lại web, kiểm tra trên trình duyệt (tải zip, mở file, nộp, xem lỗi sau AC).

Không commit cho tới khi bạn bảo.

## 7. Cần bạn chốt

1. 8 cặp như trên, hay bớt hoặc thêm?
2. Có cho xem "đáp án lỗi" trước khi AC không (mặc định có, nhưng phải xác nhận)?
3. Với cặp 8 (thi thử): ẩn chi tiết test như đề thi, hay hiện như bài luyện?
