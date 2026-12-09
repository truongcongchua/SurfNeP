---
title: "Debug khi code chạy nhưng kết quả sai"
chapter: 2
ref: "Quy trình tìm lỗi + công cụ gdb / ASan / TSan / strace; tổng hợp những lỗi đã gặp ở các bài lập trình mạng"
---

## Quy trình 4 bước (đừng sửa khi chưa tái hiện được)

1. **Tái hiện**: tìm đúng đầu vào làm sai, và làm nó sai **mỗi lần**. Với mạng: gửi từng byte, gửi dở rồi đóng, gửi dồn nhiều lệnh, nhiều client cùng lúc, client ngắt đột ngột.
2. **Khoanh vùng**: lỗi nằm ở phía client hay server? Ở bước nào (nhận, tách dòng, xử lý, gửi)? In ra trạng thái từng vòng (`buffered_len`, số byte `recv` trả về, `errno`).
3. **Một giả thuyết, một thí nghiệm**: "tôi nghĩ X sai vì Y". Sửa **đúng một chỗ**, chạy lại. Không sửa nhiều chỗ cùng lúc.
4. **Kiểm chứng**: lỗi biến mất **và** các ca khác vẫn đúng. Sửa xong một lỗi thường làm lộ lỗi kế (các lỗi chồng lên nhau).

Đọc bộ chấm: **tên test sai đầu tiên** cho biết nhóm lỗi (`stream` = ghép dòng, `robust` = client đi giữa chừng, `concurrency` = tranh chấp, `stress` = rò rỉ). "Diễn biến" cho thấy từng byte gửi và nhận.

## Công cụ

| Muốn biết | Lệnh |
|---|---|
| Server nghe ở cổng nào | `ss -ltnp` |
| Tiến trình có quay vòng 100% CPU không | `top` |
| Có rò file descriptor không | `ls /proc/$(pgrep -n server)/fd \| wc -l` |
| Chương trình gọi hệ thống nào | `strace -f -e trace=network,close ./client ...` |
| Xem byte thật sự đi qua | `nc -l 9000 \| xxd`, `python3 -c ...` |
| Chết bằng Segmentation fault ở đâu | `gdb ./server`, `run 9000`, `bt` |
| Biến có giá trị gì | `print x`, `print *ptr`, `x/16c buffer`, `display bytes_recv` |
| Dừng khi biến đổi / có điều kiện | `watch x`, `break file.c:42 if n == 0` |
| Nhiều luồng | `info threads`, `thread apply all bt` |
| Tràn mảng, dùng bộ nhớ sai | `gcc -g -O0 -fsanitize=address,undefined ...` |
| Tranh chấp dữ liệu (race) | `gcc -g -O1 -fsanitize=thread -pthread ...` |
| Cảnh báo sớm | `gcc -Wall -Wextra -Wformat-security` (đừng bỏ qua `suggest parentheses`, `format not a string literal`) |

## Những lỗi hay gặp (đã gặp ở các bài trước)

**Luồng byte TCP**
- Coi một `recv` là một dòng/một lệnh. Phải ghép vào bộ đệm, tách theo `\n`, giữ phần dư.
- `recv(buffer, ...)` thay vì `recv(buffer + buffered_len, ...)` (ghi đè phần dư); quên `buffer[buffered_len] = '\0'` trước `strchr`; `strchr` trả `NULL` mà vẫn dùng.
- Trạng thái phải sống qua các lần `recv` (như `is_first`) lại khai báo **trong** vòng lặp.
- Dùng `strlen`, `%s`, `strcpy`, `strncpy` với dữ liệu nhị phân (có `0x00`).
- Vứt phần dư (`buffered_len = 0`) hoặc bộ đệm quá nhỏ so với dòng dài nhất đề cho phép.
- Gửi thiếu `\n`, hoặc `printf("%s\n", line)` khi `line` đã có `\n`.

**Chuỗi và bộ nhớ**
- `sscanf("%s")` bỏ qua mọi khoảng trắng thừa; trả `<= 0` mà vẫn dùng biến chưa gán.
- `atoi` nhận `1x`, `-1`; `while (n = f() > 0)` sai độ ưu tiên; ngoặc sai trong điều kiện dài.
- `printf(chuỗi_từ_ngoài)`; `char buf[16]` + `snprintf` cắt im lặng; so `int` với `size_t`.

**Tài nguyên và vòng đời**
- Quên `close` (rò fd, đủ 256 thì `accept` lỗi); `close(EXIT_FAILURE)` thay `exit`.
- `recv == 0` là bên kia đã đóng: không `break` thì quay vòng 100% CPU.
- Tài nguyên loại trừ (tài khoản, vị trí, chỗ trong N client) phải trả lại **cả khi mất kết nối đột ngột**, không chỉ khi `QUIT`.
- Nhánh "đầy" gửi lỗi nhưng quên `close` và `continue`.

**Đa luồng và select**
- Truyền `&client_socket` cho luồng (biến dùng chung); `pthread_join` ngay sau `pthread_create` (chặn vòng `accept`); `strtok` không an toàn đa luồng (dùng `strtok_r`).
- "Kiểm tra rồi ghi" ngoài mutex (kho, vị trí, tài khoản).
- `select`: `FD_ZERO` + `FD_SET` lại mỗi vòng; tham số đầu là `max_fd + 1`; cập nhật `max_fd` khi có client mới.
- Luồng nhận ở client chỉ `break`/`return` thì chương trình không thoát: gọi `exit(0)`.

**Giao thức**
- Sai thứ tự kiểm tra lỗi (400 → 401 → 404 → 409); không đọc hết `n` byte dữ liệu khi từ chối; client chờ "lời chào" mà server không gửi.

## Trước khi nộp (10 điều)

1. Thử với dữ liệu gửi **từng byte** và **dồn nhiều lệnh**. 2. Thử client **đóng đột ngột** giữa chừng. 3. Thử dòng dài nhất, rỗng, `\r\n`, byte `0x00`.
4. `ls /proc/<pid>/fd | wc -l` ổn định sau 300 lượt kết nối. 5. Chạy với ASan/UBSan, không báo gì. 6. (Đa luồng) chạy với TSan, không báo race.
7. Mọi phản hồi khớp **từng ký tự** với đề (dấu cách, `\n`). 8. Mã thoát đúng (0 hay khác 0). 9. Không `printf` lẫn vào stdout nếu đề chỉ định stdout. 10. Đọc lại đề một lượt, từng câu.
