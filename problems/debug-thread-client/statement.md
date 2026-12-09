# Debug 6b: Chat client đa luồng bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 6a: Pthread echo server bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Server đóng kết nối mà client vẫn đứng chờ tôi gõ phím, không thoát."
> "Dữ liệu có byte 0x00 từ server hiện ra bị cụt."
> "Gõ một dòng ngắn nhưng server nhận cả nghìn byte, phần sau là rác."
> "Nhấn Ctrl+D (hết stdin) mà client không thoát, chờ mãi."

**Code khung có 4 lỗi.** Lỗi đa luồng ở client: **ai kết thúc chương trình** khi server đóng, và **chờ luồng nào** khi stdin hết.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Phía **client** của các bài chat, làm bằng **hai luồng** như code mẫu `pthread_client.c` (lecture note §3.4): vừa đọc bàn phím để gửi, vừa nhận tin từ server để
in ra. Cùng chức năng với bài `chat-client` (bài đó dùng `select`), nhưng ở đây **không dùng** `select`, `poll`, `fork`.

```
./chat_client <địa chỉ IP> <cổng>
```

## Yêu cầu
- Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát với mã **khác 0**.
- Sau khi kết nối, tiến trình có **đúng 2 luồng**:
  - **luồng chính** đọc stdin bằng `read(STDIN_FILENO, ...)` rồi `send` ngay đúng số byte đọc được;
  - **luồng phụ** (`pthread_create`) lặp `recv`, ghi ngay ra **stdout** đúng từng byte (kèm `fflush`).
- stdin kết thúc (EOF, `Ctrl+D`, tức `read` trả `0`): đóng kết nối và thoát với mã `0`.
- Server đóng kết nối (`recv` trả `0` hoặc `-1`, kể cả khi bị reset): **cả chương trình thoát ngay** với mã `0`, **dù stdin vẫn mở và đang im lặng**.
- Client không tự gửi byte nào lên server ngoài những gì đọc được từ stdin.

Client này không cần biết giao thức chat: nó chỉ chuyển byte hai chiều. Bạn có thể thử nó với server của bài *chat-select* / *thread-chat* của chính mình.

## Bài khởi động
Mỗi bài là một nửa của bài này:

| Bài | Luyện | Dùng lại ở bài này |
|---|---|---|
| `tcp-client-print` | Nửa "nhận và in": `recv` → `fwrite` + `fflush`, `recv <= 0` thì thoát mã 0 | Thân hàm của **luồng phụ** |
| `tcp-client-stdin` | Nửa "đọc bàn phím và gửi": `read(STDIN_FILENO)` → `send` đúng `n` byte, EOF thì đóng | Vòng lặp của **luồng chính** |

Phần mới ở bài này: hai nửa đó chạy **cùng lúc** trong hai luồng, và luồng này phải **kết thúc cả chương trình** khi luồng kia đã xong.

## Ràng buộc
- Dữ liệu hai chiều là byte bất kỳ (có `0x00`, nửa dòng chưa có `\n`): chuyển ngay và nguyên vẹn.
- Khi cả hai phía đều im lặng, chương trình phải **ngủ** (đang chờ trong `read` và `recv`), không lặp bận 100% CPU.
- Server có thể đóng thường, hoặc RST, hoặc dồn vài MB một lúc; stdin cũng có thể đổ nhiều dữ liệu.
- Biến socket (`sock`) là **biến toàn cục** dùng chung của hai luồng. Hai luồng không cùng ghi một biến nào khác nên không cần mutex.

## Bộ chấm kiểm tra
Bộ chấm dựng server giả, chạy chương trình của bạn với stdin là pipe và stdout là tệp, rồi kiểm tra: tin từ server hiện ra stdout **trong lúc stdin đang im lặng**,
tin từ stdin đến server **trong lúc server đang im lặng**, hai chiều xen kẽ không mất byte, số luồng đúng 2, và các trường hợp đóng kết nối.

## Bẫy hay gặp
- **Server đóng mà chương trình không kết thúc.** Trong `pthread_client.c` của thầy, khi server đóng thì luồng phụ chạy tới `break` rồi **chỉ luồng phụ kết thúc**;
  luồng chính vẫn kẹt trong `fgets` chờ bàn phím, tiến trình sống mãi. Luồng phụ phải gọi `exit(0)` (nó kết thúc **cả tiến trình**, mọi luồng); `return` chỉ kết thúc một luồng.
- **`return 0` ở `main` khi luồng phụ còn chạy:** `main` trả về thì mọi luồng bị dừng. Điều này là **đúng ý** ở đây (khi stdin EOF), nhưng sẽ phá bài nếu bạn
  `return` sớm ngay sau `pthread_create` (client thoát trước khi kịp làm gì).
- **`pthread_join` luồng phụ trước vòng đọc bàn phím:** luồng chính đứng chờ luồng phụ xong, không bao giờ đọc stdin. Dùng `pthread_detach`, hoặc chỉ `join` sau cùng.
- `fgets` chờ tới khi có `\n` và dừng ở byte `0x00`; `printf("%s")` cũng dừng ở `0x00`. Hãy đọc stdin bằng `read(STDIN_FILENO, buffer, sizeof(buffer))` và in bằng `fwrite(buffer, 1, n, stdout)`.
- `printf`/`fwrite` chỉ thực sự in khi gặp `\n`: tin dở dòng phải `fflush(stdout)` ngay.
- Truyền `&client` (biến cục bộ) cho luồng cũng chạy được ở đây vì `main` sống suốt, nhưng dùng biến toàn cục `sock` là đơn giản nhất.

## Gợi ý
- Mẫu hai luồng: `pthread_client.c` (`handle_recv_message` + vòng `fgets`/`send` ở `main`).
- Dọn dẹp: khi `read` trả `0`, gọi `close(sock)` rồi `return 0`. Server sẽ thấy client đóng kết nối.
