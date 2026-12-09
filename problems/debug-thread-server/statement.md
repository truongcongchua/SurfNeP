# Debug 6a: Pthread echo server bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 6b: Chat client đa luồng bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Một client kết nối và im lặng thì client khác không được phục vụ."
> "Mở nhiều client cùng lúc thì có client nhận phản hồi của người khác hoặc không nhận gì."
> "Dữ liệu nhị phân nhận về bị cụt."
> "Chạy một lúc lâu thì server không nhận thêm kết nối."
> "Mở khoảng 20 kết nối cùng lúc thì một số bị từ chối."

**Code khung có 5 lỗi.** Lỗi đa luồng chỉ lộ khi có **nhiều client cùng lúc**. Hãy dùng ThreadSanitizer (`-fsanitize=thread`) và `tools/multi_echo.py ... burst`.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 5 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Viết server chạy bằng `./server <cổng>`. Server gửi trả **nguyên vẹn từng byte** nhận được từ
client (kể cả byte `0x00` và dữ liệu nhị phân), cho đến khi client đóng kết nối.

Khác với bài *tcp-echo* (phục vụ lần lượt từng client), server này phải phục vụ **đồng thời** nhiều client
bằng **đa luồng**: mỗi client một luồng tạo bằng `pthread_create`.

- Luồng chính chỉ lặp `accept`, mỗi lần có client thì tạo một luồng riêng cho client đó rồi quay lại `accept`.
- Mỗi luồng lặp `recv` → `send` cho tới khi `recv` trả `0` (client đóng), rồi `close` socket của mình.
- Server **không được thoát** khi một client ngắt kết nối.

**Không được dùng:** `fork`, `select`, `poll`, `epoll`.

## Ví dụ

```
client gửi: "xin chao\n"    →  server gửi lại: "xin chao\n"
client gửi 3 byte 00 FF 41  →  server gửi lại: 00 FF 41
```

Hai client A và B kết nối cùng lúc: A gửi dở một nửa rồi im lặng thì B vẫn được echo ngay,
không phải chờ A.

## Bẫy kinh điển
```c
int client = accept(...);
pthread_create(&tid, NULL, worker, &client);   // SAI: mọi luồng trỏ tới cùng một biến
```
Vòng lặp tiếp theo ghi đè `client` trước khi luồng kịp đọc (code mẫu `pthread_server.c` mắc đúng lỗi
này). Hãy `malloc` một ô nhớ `int` riêng cho mỗi luồng, luồng đọc xong thì `free`. Nhớ `pthread_detach`
để luồng tự giải phóng tài nguyên khi kết thúc.

## Các hàm cần dùng

| Hàm | Làm gì | Trả về |
|---|---|---|
| `socket`, `bind`, `listen` | tạo socket nghe, gán `INADDR_ANY` + cổng `htons(atoi(argv[1]))`, bắt đầu nghe | fd / `0`; `-1` nếu lỗi |
| `accept(listener, NULL, NULL)` | chờ client, trả về socket **riêng** của client đó | fd mới, `-1` nếu lỗi |
| `pthread_create(&tid, NULL, worker, arg)` | tạo luồng chạy `void *worker(void *arg)` | `0` nếu thành công |
| `pthread_detach(tid)` | luồng tự giải phóng khi kết thúc, không cần `pthread_join` | `0` |
| `recv(fd, buf, sizeof(buf), 0)` | nhận dữ liệu | số byte; **`0` = client đóng**; `-1` lỗi |
| `send(fd, buf, n, 0)` | gửi lại đúng `n` byte vừa nhận | số byte gửi, `-1` lỗi |
| `close(fd)` | đóng socket của client (luồng làm việc này khi xong) | |

Biên dịch với `-pthread`.

## Bài khởi động
Nếu chưa quen `pthread_create`, làm hai bài này trước. Mỗi bài luyện đúng một phần của bài này và dễ hơn nó:

| Bài | Luyện | Dùng lại ở bài này |
|---|---|---|
| `thread-args` (stdio, không có mạng) | Hàm luồng `void *f(void *)`, `malloc` một ô nhớ riêng cho mỗi luồng rồi `free` trong luồng, vì sao không được truyền `&i` | Cách đưa `fd` cho luồng |
| `thread-slow-hello` (server, không có `recv`) | Vòng `accept` → `pthread_create` → `pthread_detach`, luồng tự `close(fd)`, nhiều client chờ cùng lúc | Khung server đa luồng. Phần còn lại ở bài này là vòng `recv`/`send` đã làm ở `tcp-echo` |

## Ràng buộc và bộ chấm kiểm tra
- Dữ liệu là **luồng byte** bất kỳ (kể cả `0x00`), đến thành mảnh ngẫu nhiên hoặc dính thành khối lớn (tới 1 MB).
- Client có thể ngừng gửi (`shutdown`) rồi chờ đọc: server phải gửi trả **hết** rồi mới đóng.
- Client có thể gửi tới khi đầy bộ đệm rồi mới đọc: server phải gửi đủ, không được bỏ client.
- Chương trình chạy với giới hạn **256 file descriptor** (mỗi socket đang mở chiếm một fd, chỉ trả lại khi
  `close()`). Bộ chấm cho **300 client lần lượt vào-ra**: mỗi client kết nối, echo, đóng rồi mới tới client sau.
  Tổng 300 lớn hơn 256 nên chỉ cần quên `close()` ở một nhánh (kể cả nhánh lỗi) là `accept()` báo `EMFILE`
  và server ngừng nhận client. Luồng nào kết thúc cũng phải `close` fd của nó.
- Tới 50 client cùng lúc. Một client không đọc phản hồi không được làm treo client khác.

## Kiến thức nền
Lecture notes §3.4; code mẫu `pthread_server.c`.
