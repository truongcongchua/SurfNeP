# Server Telnet đa luồng

Viết `./telnet_server <cổng>` phục vụ nhiều client, mỗi client bởi **một luồng** (`pthread_create` + `pthread_detach`).
**Không được dùng:** `select`, `poll`, `epoll`, `fork`. Gọi `system()` thì được.
(Bài *telnet-select* và *telnet-fork* dùng cùng giao thức với `select()` và `fork()`.)

## Giao thức (mỗi thông điệp từ client là một dòng, bỏ `\r` cuối dòng)

**1. Đăng nhập.** Dòng đầu có dạng `<user> <pass>` (đúng một dấu cách). Nếu cặp này có trong tệp
`accounts.txt` ở thư mục hiện hành (mỗi dòng một cặp `user pass`) thì server trả `LOGIN OK`.
Ngược lại trả `LOGIN FAIL` và client được thử lại. Mọi dòng gửi trước khi đăng nhập thành công
đều được coi là một lần đăng nhập.

**2. Chạy lệnh.** Sau khi đăng nhập, mỗi dòng là một lệnh shell. Server chạy lệnh, gom **cả stdout
lẫn stderr**, rồi gửi:

```
OUTPUT <n>\n
<đúng n byte kết quả>
```

**3. Thoát.** Dòng `exit` thì server trả `BYE` và đóng kết nối.

## Ví dụ

```
→ admin admin          ← LOGIN OK
→ echo hello           ← OUTPUT 6\nhello\n
→ true                 ← OUTPUT 0\n
→ exit                 ← BYE
```

## Điều bài này kiểm tra thêm
Một client chạy lệnh **chậm** (`sleep 1.5; echo xong`) thì client khác vẫn được trả lời ngay.
Phiên bản `select()` không làm được điều này vì `system()` chặn cả server.

## Ràng buộc và bộ chấm kiểm tra
- Đăng nhập phải **khớp nguyên dòng** với một dòng của `accounts.txt` (phân biệt hoa thường; thừa/thiếu dấu cách,
  tab, tiền tố như `admin adm` đều là `LOGIN FAIL`). Bỏ `\r` cuối dòng. Mọi dòng trước khi đăng nhập thành công,
  kể cả `exit`, đều là một lần đăng nhập.
- Một dòng lệnh dài tới 1000 byte và có thể gồm **nhiều lệnh** (`echo a; echo b`, `a | b`): gom kết quả của cả
  dòng (gợi ý: `system("{ <lệnh>\n} > tệp 2>&1")`). Dòng lệnh rỗng → `OUTPUT 0`. Chỉ đúng dòng `exit` mới thoát
  (`exit 3`, `exitnow` là lệnh shell bình thường). Đã đăng nhập rồi thì dòng giống tài khoản (`admin admin`) cũng chỉ
  là một lệnh shell. Nếu `exit` nằm giữa nhiều dòng gửi dính nhau: chạy các lệnh trước nó, trả `BYE`, đóng, bỏ các dòng sau.
- `n` là **số byte thật** của kết quả: kết quả có thể chứa byte `0x00` (không dùng `strlen`), có thể rỗng, hoặc
  lớn tới vài MB.
- Lệnh có thể đến từng byte một, hoặc dòng đăng nhập + hàng chục lệnh dính nhau trong một lần gửi.
- Chương trình chạy với giới hạn 256 file descriptor: bộ chấm thử 300 lần đăng nhập sai và 300 phiên liên tiếp (nhớ `fclose`/`close`).
- Hàng chục phiên chạy lệnh cùng lúc, mỗi phiên phải nhận đúng kết quả của riêng mình.

## Hai cái bẫy của đa luồng
1. **Truyền `&c` cho luồng:** biến `c` của vòng `accept` bị ghi đè khi client kế tiếp đến. `malloc` một ô `int` cho mỗi
   luồng (luồng `free` sau khi đọc), như `thread-args` / `thread-slow-hello`.
2. **Tệp kết quả đặt tên theo `getpid()`:** các luồng của cùng một tiến trình có **cùng pid**, nên hai client chạy
   lệnh cùng lúc sẽ ghi đè tệp của nhau. Dùng số `fd` của client (duy nhất trong số các client đang sống) hoặc một
   bộ đếm có khóa mutex.

Khác `telnet-fork`: không có zombie để thu dọn, nhưng luồng **phải tự `close(fd)`** khi xong (mọi luồng dùng chung bảng fd).

## Kiến thức nền
Lecture notes §3.4; code mẫu `pthread_server.c`, `telnet_server.c`.
