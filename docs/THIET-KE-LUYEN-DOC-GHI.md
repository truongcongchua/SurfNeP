# Thiết kế bộ bài "Luyện hàm đọc ghi trong C"

Trạng thái: **đã duyệt (05/12/2026) và làm xong cả 19 bài**; xem bảng "Bài đã làm" ở cuối tệp. Một số chi tiết khi làm khác bản thiết kế
(ví dụ bài 7 và 11 nhận `FILE *in, FILE *out` thay vì dùng `stdin`/`stdout`, vì harness chiếm `stdin` để chạy kịch bản).

## Mục tiêu

Mỗi bài luyện thuộc một nhóm hàm: tham số, giá trị trả về, cách báo hết dữ liệu và cách báo lỗi.
Mỗi bài có một bẫy chính, và bẫy đó đúng là chỗ hay nhớ sai của nhóm hàm. Test bắt được bẫy đó.

Các bài đi từ stdin/stdout, sang tệp văn bản, tệp nhị phân, rồi fd POSIX.
Cuối cùng nối sang các bài socket **đã có** (không viết lại).

## Quy ước chung

- **Kiểu bài.** Bài nhóm A là `stdio` (stdin → stdout). Bài làm việc với tệp là `function`:
  người làm chỉ viết hàm, `tests/harness.c` của bộ chấm tạo tệp riêng cho từng test, gọi hàm,
  rồi in kết quả và nội dung tệp ra để so sánh. Như vậy mỗi test có tệp đầu vào riêng.
  Thư mục `files/` thì dùng chung cho mọi test, nên không đủ.
- **Rò fd.** Bài nộp chạy với `RLIMIT_NOFILE 256`. Harness gọi hàm khoảng 300 lần, nên quên `fclose`/`close`
  (kể cả ở nhánh lỗi) sẽ bị bắt.
- **Hàm được dùng.** Đây là hàm libc, không phải API mạng, nên được dùng tự do (theo quy tắc ngày 26/11).
  Bài nhóm D chỉ dùng `open/read/write/close`, giống lab08 và code mẫu của thầy.
- **Như các bài khác:** mỗi bài có solution.c, wrong/*.c, mutants.yaml, gợi ý 3 bậc trong knowledge/hints.yaml,
  và `judge.py selftest` phải xanh.
- **Study plan mới** `plans/luyen-doc-ghi.yaml`: 5 phần A–E như dưới đây, khoảng 7 ngày.

---

## A. stdin/stdout (`stdio`)

### 1. `io-fgets-lines`: Đánh số dòng (easy, ~20 test)
- **Đề:** Đọc stdin từng dòng. In `<i> <độ dài>: <dòng>` cho mỗi dòng, trong đó độ dài không tính `\n`.
  Mỗi dòng dài tối đa 1000 ký tự.
- **Hàm luyện:** `fgets` (trả `NULL` khi hết), `strcspn` để bỏ `\n`.
- **Bẫy:**
  - `fgets` giữ lại `\n`, nên độ dài bị lệch 1.
  - Dòng cuối không có `\n`.
  - Có dòng rỗng.
  - Dòng dài 1000 ký tự: bộ đệm 1001 byte sẽ cắt dòng làm hai lần đọc, vì cần đủ chỗ cho `\n` và `\0`.

### 2. `io-fgetc-wc`: Tự viết `wc` (easy, ~20 test)
- **Đề:** In số byte, số dòng, số từ của stdin.
- **Hàm luyện:** `fgetc` trả `int`; `EOF`.
- **Bẫy:**
  - Lưu kết quả vào `char` thì byte `0xFF` bị hiểu là `EOF`, nên dừng sớm.
  - Đầu vào có byte `\0`, nên cách dùng `fgets` + `strlen` đếm sai.
  - Đầu vào rỗng.

### 3. `io-sscanf-parse`: Kiểm tra bản ghi (easy, ~25 test)
- **Đề:** Mỗi dòng có dạng `<mssv> <tên> <điểm>`. In `OK <tên> <điểm %.2f>` hoặc `ERR`.
  Sai số trường, có trường thừa, hoặc điểm không phải số thì in `ERR`.
- **Hàm luyện:** giá trị trả về của `sscanf` (số trường đọc được); độ rộng `%19s` để chống tràn.
- **Bẫy:**
  - Chỉ kiểm tra `!= EOF` thay vì `== 3`.
  - Có trường thừa: dùng mẹo thêm một `%1s` vào cuối định dạng, và kiểm tra `sscanf` trả về đúng 3.
  - Tên dài 200 ký tự làm tràn bộ đệm (sanitizer bắt).

### 4. `io-printf-format`: In bảng điểm căn lề (easy, ~15 test)
- **Đề:** In bảng có cột `%-10s|%5d|%8.2f`. Tên dài hơn 10 ký tự thì cắt còn 7 ký tự và thêm `...`.
- **Hàm luyện:** `printf` với độ rộng, độ chính xác và căn trái; `snprintf` với kích thước bộ đệm
  và giá trị trả về (độ dài "đáng lẽ" ghi).
- **Bẫy:**
  - Tên dài đúng 10 hoặc 11 ký tự.
  - Làm tròn `%.2f`.
  - Số âm.

---

## A2. Chuỗi và bộ đệm trong bộ nhớ (`stdio`, riêng S6 là `function`)

Nhóm này không đọc ghi tệp. Đây là các hàm dùng để tách và dựng thông điệp sau khi đã đọc vào bộ đệm,
và chính là phần việc của mọi server: tách lệnh, đổi số, dựng phản hồi.
Làm nhóm này sau bài 3 và 4.

### S1. `io-sscanf-fields`: Tách trường bằng `sscanf` nâng cao (medium, ~30 test)
- **Đề:** Đọc các dòng dạng `SEARCH HAN|SGN|2026-12-20`, `LOGIN user=an pass=1 2`, `PRICE 1250000`.
  In từng trường tách được, hoặc `ERR`.
- **Hàm luyện:**
  - `%[^|]`: đọc tới ký tự `|`.
  - `%[^=]=%s`: tách `key=value`.
  - `%n`: lấy vị trí đã đọc tới, để xử lý phần còn lại.
  - `%d` và `%ld`.
- **Bẫy:**
  - `%s` dừng ở dấu cách, nên giá trị có dấu cách bị cắt.
  - Trường rỗng (`HAN||2026`): `%[^|]` không khớp chuỗi rỗng và `sscanf` dừng.
  - Quên giới hạn độ rộng trong `%[^|]` (phải viết `%15[^|]`).

### S2. `io-strtok-split`: Tách theo dấu phân cách (easy, ~20 test)
- **Đề:** Mỗi dòng là danh sách phân cách bởi `,` hoặc `;`. In số phần tử và từng phần tử.
- **Hàm luyện:** `strtok(s, delim)` ở lần gọi đầu, `strtok(NULL, delim)` ở các lần sau; trả `NULL` khi hết.
- **Bẫy:**
  - `strtok` gộp các dấu phân cách liền nhau, nên `a,,b` cho ra 2 phần tử chứ không phải 3.
    Đề yêu cầu đúng cách hiểu này, và gợi ý giải thích vì sao.
  - `strtok` sửa chuỗi gốc, nên in lại dòng gốc sau khi tách sẽ sai.
  - Gọi `strtok` lồng nhau, ví dụ tách `,` rồi tách `=` bên trong, làm hỏng trạng thái của vòng ngoài.

### S3. `io-strtol-check`: Đổi chuỗi sang số có kiểm tra (easy, ~25 test)
- **Đề:** Mỗi dòng là một token. In `INT <giá trị>` nếu token là số nguyên hợp lệ trong khoảng `int`,
  ngược lại in `BAD`.
- **Hàm luyện:**
  - `atoi`: không báo lỗi; `atoi("abc")` và `atoi("0")` đều trả 0.
  - `strtol(s, &end, 10)`: kiểm tra `end != s` và `*end == '\0'`.
- **Bẫy:**
  - `12abc` phải là `BAD`, nhưng `atoi` trả 12.
  - Chuỗi rỗng.
  - Có dấu `+` hoặc `-`.
  - Giá trị vượt `int`: so sánh với `INT_MAX`; không dùng `errno` cũng giải được.

### S4. `io-str-match`: So khớp lệnh (easy, ~20 test)
- **Đề:** Nhận lệnh như `QUIT`, `LIST`, `GET <tên>`. Tìm từ khoá trong nội dung.
- **Hàm luyện:**
  - `strcmp`: trả 0 khi **bằng nhau**.
  - `strncmp`: so sánh tiền tố.
  - `strchr` / `strrchr`: tìm ký tự.
  - `strstr`: tìm chuỗi con, trả con trỏ hoặc `NULL`.
- **Bẫy:**
  - Viết `if (strcmp(a, b))` hiểu thành "bằng nhau", trong khi điều kiện đó đúng khi chúng khác nhau.
  - `strncmp(cmd, "GET", 3)` khớp nhầm `GETX`.
  - Lấy vị trí bằng `p - s` khi `strchr` trả `NULL`.

### S5. `io-snprintf-build`: Dựng thông điệp nhiều phần (easy, ~20 test)
- **Đề:** Dựng phản hồi `200 OK <n>\n` rồi đến n dòng kết quả, ghép vào một bộ đệm cỡ cố định.
  Nếu bộ đệm không đủ chỗ thì in `413 TOO LARGE`.
- **Hàm luyện:**
  - `len += snprintf(buf + len, cap - len, ...)`.
  - Giá trị trả về lớn hơn hoặc bằng chỗ còn lại nghĩa là bị cắt.
  - So sánh với `sprintf` và `strcat`.
- **Bẫy:**
  - `strcat` hoặc `sprintf` làm tràn bộ đệm (sanitizer bắt).
  - Cộng `len` vượt quá `cap` rồi lại gọi `snprintf` với kích thước âm (`cap - len` âm, đổi sang `size_t` thành số rất lớn).

### S6. `io-memmove-buffer`: Bộ đệm tích luỹ dòng (medium, ~30 test, `function`)
- **Hàm:** `int feed(Buf *b, const char *data, int n, void (*on_line)(const char *))`.
  - Nối từng mảnh dữ liệu vào bộ đệm.
  - Mỗi khi đủ một dòng thì gọi `on_line`.
  - Phần dữ liệu còn dư được dời về đầu bộ đệm.
- **Hàm luyện:** `memcpy` (vùng không chồng lấn), `memmove` (vùng chồng lấn), `memchr` để tìm `\n`, `memset`.
- **Bẫy:**
  - Dùng `memcpy` khi vùng nguồn và đích chồng lấn: ASan báo `memcpy-param-overlap`.
  - Dùng `strchr`, nên gặp byte `\0` trong dữ liệu là hỏng.
  - Mảnh dữ liệu cắt ngay giữa dòng.
- Đây chính là kỹ thuật bộ đệm riêng cho từng client trong `select-line-len` và `chat-select`.

---

## B. Tệp văn bản (`function`)

### 5. `io-fopen-copy`: Chép tệp và viết hoa (easy, ~25 test)
- **Hàm:** `int copy_upper(const char *src, const char *dst)`. Trả số dòng đã chép.
  Nếu không mở được `src` thì trả `-1` và không tạo `dst`.
- **Hàm luyện:** `fopen` (các chế độ `"r"`/`"w"`, trả `NULL` khi lỗi), `fgets`/`fputs`, `fclose`.
- **Bẫy:**
  - Quên `fclose`: harness đọc `dst` ngay sau khi hàm trả về, nên thấy thiếu dữ liệu chưa được flush.
  - Rò `FILE*` ở nhánh lỗi: harness gọi 300 lần thì hết fd.
  - `dst` có sẵn và dài hơn: phải dùng `"w"` để cắt nội dung cũ.

### 6. `io-fprintf-fscanf`: Lưu và đọc danh sách điểm (medium, ~35 test)
- **Hàm:**
  - `int save_scores(const char *path, const Score *a, int n)`: ghi bằng `fprintf`.
  - `int append_score(const char *path, const Score *s)`: dùng chế độ `"a"`.
  - `int load_scores(const char *path, Score *a, int max)`: đọc bằng `fscanf`.
    Dừng ở bản ghi hỏng đầu tiên, và không đọc quá `max` bản ghi.
- **Hàm luyện:** giá trị trả về của `fscanf`: `3`, `0` hoặc `EOF`; chế độ `"a"` khác `"w"` thế nào.
- **Bẫy:**
  - `while (!feof(fp))` lặp thừa bản ghi cuối.
  - Viết `while (fscanf(...) != EOF)` thì gặp dòng hỏng sẽ lặp vô hạn (TLE).
  - `append` mở bằng `"w"` làm mất dữ liệu cũ.
  - Tệp có hơn `max` bản ghi.

### 7. `io-text-db`: CSDL tài khoản dạng văn bản (medium, ~40 test, gần với BTL)
- **Hàm:** `int db_main(const char *path)`.
  - Nạp `accounts.txt` (mỗi dòng `user pass balance`).
  - Đọc lệnh từ stdin: `GET u`, `ADD u p b`, `SET u b`, `DEL u`, `QUIT`.
  - Khi gặp `QUIT` hoặc hết stdin thì ghi lại toàn bộ tệp.
  - Harness in phản hồi của hàm, rồi in nội dung tệp sau cùng.
- **Hàm luyện:** kết hợp `fgets` + `sscanf` (đọc tệp), `fprintf` (ghi lại tệp), `fgets` (đọc lệnh).
- **Bẫy:**
  - Mở `"w"` trước khi đọc xong tệp thì mất dữ liệu.
  - Dòng có `\r` ở cuối.
  - Tệp rỗng.
  - 1000 tài khoản.
  - Hết stdin mà không có `QUIT` vẫn phải lưu.

---

## C. Tệp nhị phân (`function`)

### 8. `io-fread-copy`: Chép tệp nhị phân theo khối (medium, ~25 test)
- **Hàm:** `long copy_file(const char *src, const char *dst)`. Trả số byte đã chép.
- **Hàm luyện:** `fread(buf, 1, N, fp)` trả số byte thực đọc; `fwrite` chỉ ghi đúng số byte đó.
- **Bẫy:**
  - `fwrite(buf, 1, sizeof buf, ...)` ở khối cuối làm tệp đích bị dài ra.
  - Dùng `fgets`/`strlen` thì hỏng ở byte `\0`.
  - Tệp rỗng.
  - Kích thước đúng bằng bội số của bộ đệm.
  - Tệp 2 MB.

### 9. `io-struct-bin`: Lưu mảng struct nhị phân (medium, ~30 test)
- **Hàm:**
  - `int save_bin(const char *path, const Rec *a, int n)`.
  - `int load_bin(const char *path, Rec *a, int max)`.
- **Hàm luyện:** `fwrite(a, sizeof(Rec), n, fp)`; `fread` trả **số phần tử**, không phải số byte.
- **Bẫy:**
  - Viết `fread(a, n*sizeof(Rec), 1, fp)` thì nhận về 0 hoặc 1.
  - Tệp bị cắt dở giữa một bản ghi: bỏ bản ghi dở.
  - Tệp có hơn `max` bản ghi.

### 10. `io-fseek-record`: Truy cập ngẫu nhiên bản ghi (medium, ~35 test)
- **Hàm:**
  - `int rec_count(path)`: dùng `fseek(END)` + `ftell`, rồi chia cho `sizeof(Rec)`.
  - `int rec_get(path, idx, Rec *out)`.
  - `int rec_put(path, idx, const Rec *r)`: ghi đè tại chỗ, hoặc `idx == count` để nối thêm.
  - Chỉ số ngoài phạm vi thì trả `-1`.
- **Hàm luyện:** `fseek` (`SEEK_SET`/`SEEK_END`), `ftell`, chế độ `"r+b"`.
- **Bẫy:**
  - Mở `"w+b"` hoặc `"wb"` thì xoá sạch tệp.
  - Tính độ lệch sai (`idx` thay vì `idx*sizeof`).
  - Kiểm tra cận `idx` sai.

### 11. `io-bin-db`: CSDL bản ghi cố định (hard, ~60 test, bài tổng hợp)
- **Đề (`function`):** `int bindb_main(const char *path)` đọc lệnh từ stdin và thao tác trực tiếp trên tệp.
  - Lệnh: `ADD`, `GET id`, `UPD id ...`, `DEL id` (đánh dấu đã xoá), `LIST`, `COUNT`, `COMPACT`.
  - `COMPACT` ghi ra tệp tạm, rồi dùng `rename` thay tệp cũ.
  - **Không được** nạp cả tệp vào RAM: harness giới hạn bộ nhớ và dùng tệp lớn.
- **Hàm luyện:** tất cả các hàm của nhóm C, cộng thêm `fgets` + `sscanf` để đọc lệnh.
- **Bẫy:**
  - Thiếu `fseek`/`fflush` giữa lần đọc và lần ghi trên cùng một luồng `"r+b"` (quy tắc của chuẩn C).
  - Bản ghi đã xoá vẫn hiện ra.
  - `COMPACT` để lại tệp tạm.

---

## D. fd POSIX (`function`), cầu nối sang socket

### 12. `io-open-read-write`: Chép tệp bằng `open`/`read`/`write` (easy, ~25 test)
- **Hàm:** `long fd_copy(const char *src, const char *dst)`.
- **Hàm luyện:** các cờ `O_WRONLY|O_CREAT|O_TRUNC` và quyền `0644`; `read` trả `0` là hết, `-1` là lỗi;
  `write(fd, buf, n)` với `n` là số byte vừa đọc; `close`.
- **Bẫy:**
  - Thiếu `O_TRUNC` khi `dst` cũ dài hơn.
  - Viết `write(fd, buf, sizeof buf)`.
  - Không thêm `'\0'` sau khi `read` rồi dùng như chuỗi.
  - Rò fd.

### 13. `io-readn`: Đọc đủ n byte (medium, ~30 test)
- **Hàm:** `ssize_t readn(int fd, void *buf, size_t n)`.
  Harness ghi vào pipe thành từng mảnh ngẫu nhiên, có lúc trễ.
  Hàm trả về ít hơn `n` nếu gặp EOF.
- **Hàm luyện:** `read` có thể trả về ít hơn số byte yêu cầu; phải lặp và cộng dồn con trỏ.
- **Bẫy:**
  - Đọc một lần duy nhất.
  - Quên dịch con trỏ `buf + got`.
  - Lặp vô hạn khi `read` trả `0`.
- Đây là bài khởi động cho `length-prefix` / `sv-struct` / `tcp-put-get`.
- Không làm bài `writen`, vì `send` chặn trên Linux không bao giờ ghi thiếu và code mẫu của thầy cũng không dùng.

---

## E. Áp dụng lên socket (bài đã có, chỉ đưa vào plan)

| Bài có sẵn | Nối với bài mới |
|---|---|
| `stdin-forward` | `read`/`write` trên fd 0/1, giống bài 12 |
| `tcp-recv-line` | `fgets` (bài 1), nhưng làm trên socket bằng `recv` |
| `tcp-read-block` | đọc nhiều dòng tới `END` |
| `tcp-append-log` | `open` với `O_APPEND`, giống `"a"` ở bài 6 |
| `tcp-send-file` | `fread` (bài 8) rồi `send` |
| `length-prefix` | `readn` (bài 13) |
| `sv-struct` | struct nhị phân (bài 9) qua mạng |

## Tóm tắt

19 bài mới, 7 bài có sẵn. Độ khó: easy 10, medium 8, hard 1.
Thứ tự làm: 1 → 4, S1 → S6, rồi 5 → 7, 8 → 11, 12 → 13, cuối cùng là các bài ở phần E.

## Bài đã làm

Study plan: `plans/luyen-doc-ghi.yaml` (30 bài, 6 chủ đề). Thẻ tra nhanh: `knowledge/io-functions.md`. Gợi ý 3 bậc: `knowledge/hints.yaml`.

| Số trong thiết kế | Mã bài | Kiểu | Hàm luyện chính |
|---|---|---|---|
| 1 | `io-fgets-lines` | stdio | `fgets`, `strcspn` |
| 2 | `io-fgetc-wc` | stdio | `fgetc`, `EOF` |
| 3 | `io-sscanf-parse` | stdio | giá trị trả về của `sscanf` |
| 4 | `io-printf-format` | stdio | `printf` độ rộng/căn lề, `snprintf` |
| S1 | `io-sscanf-fields` | stdio | `%[^...]`, `%n`, `%lld` |
| S2 | `io-strtok-split` | stdio | `strtok`, `strtok_r` |
| S3 | `io-strtol-check` | stdio | `strtol`, `atoi` |
| S4 | `io-str-match` | stdio | `strcmp`, `strncmp`, `strchr`, `strrchr`, `strstr` |
| S5 | `io-snprintf-build` | stdio | `snprintf` cộng dồn, độ dài đáng lẽ ghi |
| S6 | `io-memmove-buffer` | function | `memcpy`, `memmove`, `memchr` |
| 5 | `io-fopen-copy` | function | `fopen`, `fclose`, `fgets`, `fputs` |
| 6 | `io-fprintf-fscanf` | function | `fprintf`, `fscanf`, chế độ `"a"` |
| 7 | `io-text-db` | function | nạp, sửa, ghi lại tệp văn bản |
| 8 | `io-fread-copy` | function | `fread`, `fwrite` |
| 9 | `io-struct-bin` | function | `fread`/`fwrite` với `size`, `nmemb` |
| 10 | `io-fseek-record` | function | `fseek`, `ftell`, `"r+b"` |
| 11 | `io-bin-db` | function | tổng hợp, `rename` |
| 12 | `io-open-read-write` | function | `open`, `read`, `write`, `close` |
| 13 | `io-readn` | function | vòng lặp `read` |
| P0 | `io-strtod-check` | stdio | `strtod` (2 tham số, không có `base`), `atof`, tràn trên và tràn dưới |
| P1 | `io-sprintf-vs-fprintf` | stdio | `sprintf` (đích là chuỗi) khác `fprintf` (đích là luồng); giá trị trả về; `'\n'` được tính, `'\0'` thì không |
| P2 | `io-sprintf-fprintf-file` | stdio | `fprintf` = `sprintf` + `fwrite(rec, 1, n)`; dữ liệu chỉ vào tệp sau `fclose`; không dùng dữ liệu làm định dạng |
| P3 | `io-sprintf-write-order` | stdio | `sprintf` + `write(1, buf, n)` trộn với `fprintf(stdout)`: bộ đệm stdio và `fflush` |

Bộ chấm dùng chung cho các bài kiểu function về tệp: `judge/runner/iosim.py` (mô phỏng hệ tệp bằng Python, làm oracle) và `tests/iolib.h` (bản sao trong mỗi bài).
