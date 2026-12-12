# Dự án: che mật khẩu, token, giấy tờ trong log

Server của project ghi **mọi dòng gửi và nhận** vào file log (yêu cầu của đề bài). Nhưng log không được chứa mật khẩu, token phiên, link
thanh toán hay số giấy tờ. Hai hàm dưới đây (trong `server/core/log.c`) là chỗ duy nhất làm việc đó; bộ chấm đưa sẵn `log.h` và `size_limits.h` **nguyên văn của project**.
Bạn viết hai hàm, không viết `main`; các hàm khác trong `log.h` (ghi file, mutex) không được gọi.

```c
void log_extract_command(const char *line, char *out, size_t out_size);
void log_redact(const char *command, bool is_response, const char *line, char *out, size_t out_size);
```

`out_size >= 1` ở mọi lời gọi; kết quả luôn là chuỗi C hợp lệ trong `out`, không ghi quá `out_size` byte.

## `log_extract_command` — tên lệnh của một dòng thô

Chép **trường đầu** của `line` (từ đầu đến dấu `|` đầu tiên, hoặc hết chuỗi) vào `out`, nhưng **giải mã `%XX`** giống server
(`codec_split`), vì server chạy `LOG%49N` như `LOGIN` và log phải che theo đúng lệnh được chạy:

- `%XX` hợp lệ (hai chữ số hex, hoa hoặc thường) thành một byte; `%` không theo sau bởi hai chữ số hex thì **giữ nguyên** là ký tự `%`.
- `%00` thì **dừng ngay**, giữ phần đã chép (không được nhét byte 0 vào chuỗi).
- Byte đã giải mã, kể cả `|` (`%7C`), được chép như byte thường; dấu `|` **thật** mới kết thúc tên lệnh.
- Không chép quá `out_size - 1` ký tự (cắt cụt); không bao giờ xử lý nửa vời một `%XX` ở sát giới hạn (đủ chỗ cho byte đã giải mã hay không mới là điều kiện).

## `log_redact` — thay trường nhạy cảm bằng `***`

Chép `line` vào `out`, thay **nguyên một trường** (giữa hai `|`) bằng `***` khi trường đó nằm trong bảng. Vị trí trường đếm từ **0**, trường 0 là tên lệnh
hoặc `RES`. `command` là tên lệnh của **yêu cầu** đang xử lý (dòng phản hồi `RES|...` không mang tên lệnh); `is_response` cho biết `line` là yêu cầu hay phản hồi.

| `is_response` | Lệnh | Trường bị che |
|---|---|---|
| yêu cầu | `REGISTER` | 4 (mật khẩu) |
| yêu cầu | `LOGIN` | 3 (mật khẩu) |
| yêu cầu | `RESUME` | 2 (token) |
| yêu cầu | `BOOK` | `9 + 5k`, `k = 0, 1, 2...` (số giấy tờ của hành khách thứ `k`) |
| phản hồi | `LOGIN`, `RESUME` | 7 (token) |
| phản hồi | `PAY` | 4 (link thanh toán) |
| phản hồi | `TICKET` | 7 (số giấy tờ) |

Quy tắc đi kèm:

1. **Tên lệnh so không phân biệt hoa thường** (kiểu ASCII): `login`, `LoGiN` đều bị che.
2. Dòng **phản hồi** chỉ bị che khi là phản hồi thành công: trường 2 của nó là đúng `100` (`RES|7|100|OK|...`). `1000`, `10`, `101`, `203`, trường rỗng, hoặc dòng
   chỉ có 2 trường thì **không** che gì. (Bộ chấm chỉ nhìn trường 2, không đòi trường 0 phải là `RES`.)
3. Quy tắc của yêu cầu chỉ áp dụng khi `is_response == false` và ngược lại.
4. **Trường rỗng không che** (giữ nguyên để thấy trường bị bỏ trống). Dòng thiếu trường cần che thì không che gì. Trường dư ở sau không bị che.
5. Các trường còn lại, kể cả `%XX`, dấu cách, byte `>= 0x80`, LF/CR, được chép **nguyên văn** (LF đứng trong trường bị che sẽ mất theo trường đó).
6. **Không đủ chỗ** (kết quả cả `\0` dài hơn `out_size`) thì không được ghi dở: thà mất thông tin còn hơn lộ. Khi đó `out` là chuỗi
   `"<command>|***"` (cắt cụt nếu cả chuỗi này cũng không vừa `out_size`).

## Bộ chấm kiểm tra

Harness đọc kịch bản `RED`, `CMD` và `PIPE` (lấy tên lệnh bằng bộ đệm `COMMAND_NAME_SIZE` rồi che yêu cầu và phản hồi, đúng như `log_message` của project).
Có ca thử mọi dòng trong bảng, chữ hoa thường lẫn lộn, `LOG%49N`, `%00`, `%` hỏng, trường rỗng, thiếu và thừa trường, `RES|..|1000`, bộ đệm vừa khít và thiếu 1 byte,
dòng `BOOK` 4095 byte, UTF-8, và dòng ngẫu nhiên. Bộ đệm có canary phía sau.

## Ví dụ

`PIPE` yêu cầu `LOG%49N|3|hien|pw` cho `cmd=LOGIN` và dòng log `LOG%49N|3|hien|***`; với phản hồi `RES|4|100|OK|7|hien|0|abcdef` của `LOGIN` cho `RES|4|100|OK|7|hien|0|***`.

## Kiến thức nền

Lỗi hay gặp: so tên lệnh theo chữ hoa, quên giải mã `%XX` (client gửi `LOG%49N` để tránh bị che), dùng `strcpy` rồi che sau (có lúc dòng gốc nằm trong log), hoặc khi hết chỗ lại ghi dở dữ liệu.
Che ở **một** hàm duy nhất rồi mọi nơi (log file, `stderr`) đều gọi nó là cách duy nhất để không sót.
