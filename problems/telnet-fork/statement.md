# Server Telnet đa tiến trình

Viết `./telnet_server <cổng>` phục vụ nhiều client, mỗi client bởi **một tiến trình con** (`fork`).
**Không được dùng:** `select`, `poll`, `epoll`, `pthread`. Gọi `system()` thì được.
(Bài *telnet-select* dùng cùng giao thức nhưng với `select()`.)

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
- Bộ chấm đếm zombie sau khi 30 phiên kết thúc **cùng lúc** (nhiều `SIGCHLD` bị gộp làm một).

## Hai cái bẫy
1. **Zombie:** cha phải `waitpid` các con đã kết thúc (handler `SIGCHLD` như `forking_server.c`:
   `signal(SIGCHLD, handler)`, handler gọi `waitpid(-1, NULL, WNOHANG)` **trong vòng `while`** vì nhiều
   `SIGCHLD` có thể bị gộp làm một).
2. **Cha chờ con:** đừng gọi `wait` ngay sau `fork` trong tiến trình cha, nếu không cha đứng chờ client này
   xong mới `accept` được client tiếp theo (mất tác dụng của đa tiến trình).

## Kiến thức nền
Lecture notes §3.3; code mẫu `forking_server.c`, `telnet_server.c`.
