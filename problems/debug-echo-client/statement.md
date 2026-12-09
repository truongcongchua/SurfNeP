# Debug 1b: Echo client bị lỗi

Đây là bài **luyện debug**. Bạn nhận một client đã viết sẵn, **biên dịch được và chạy được**, nhưng chưa đúng đề.
Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 1a: Echo server bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Yêu cầu đúng của client

Chạy bằng `./client <địa chỉ IP> <cổng>`. Server là server echo: nhận một dòng thì gửi lại đúng dòng đó.

1. Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr` và thoát với mã **khác 0**.
2. Đọc `stdin` từng dòng (mỗi dòng ≤ 1000 byte). Với mỗi dòng: gửi nội dung dòng đó **kèm đúng một `\n`** cho server,
   rồi **đợi nhận đủ một dòng** phản hồi (kết thúc bằng `\n`), in dòng đó ra `stdout`, rồi mới đọc dòng kế.
   - Dòng cuối của `stdin` có thể không có `\n`: vẫn gửi nó kèm `\n`.
   - Dòng trống thì gửi đúng 1 byte `\n`, và in một dòng trống.
3. Hết `stdin`: `close` socket, thoát mã `0`.
4. Nếu server đóng kết nối giữa chừng (`recv` trả `0` hoặc `-1`): `close` socket, thoát mã `0`.
   Chỉ in những dòng echo **đã nhận đủ**; dòng echo nhận dở thì không in.

## Ví dụ

```
stdin:   xin chao⏎  hai⏎
gửi:     "xin chao\n"   rồi   "hai\n"            (mỗi dòng đợi echo xong mới gửi dòng kế)
stdout:  xin chao⏎  hai⏎
```

## Báo cáo lỗi từ người dùng

> "Tôi chạy thử với server echo thì chạy ổn, nhưng nhóm bên server dùng server theo dòng thì client không nhận được gì."
> "Có lúc client in thiếu chữ, có lúc dòng bị đứt làm hai phần."
> "Tắt server đi rồi chạy client thì nó báo lỗi kết nối, nhưng vẫn đứng đó chờ tôi gõ dòng, không chịu thoát."
> "Sau khi sửa được một chỗ, mỗi dòng in ra lại cách nhau một dòng trống."

**Code khung có 4 lỗi.** Chúng **che nhau**: có hai lỗi mà khi chạy với server echo ở máy bạn, hai lỗi đó bù trừ nhau nên
trông như đúng. Bộ chấm so với **đề bài**, không so với server của bạn, nên sửa một lỗi thì lỗi kia mới lộ ra.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL).
2. Biên dịch và chạy theo `CHAY.txt` (dùng `server.c` đi kèm, hoặc `nc -l 9000` để tự đóng vai server).
3. Tìm lỗi bằng gdb, `printf`, `strace`, hoặc bật ASan; sửa từng lỗi một.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

## Ràng buộc và bộ chấm kiểm tra
- Phản hồi echo có thể đến **cắt vụn** (từng byte, hay `\n` đến sau cùng một mình), hoặc đến chậm.
- Client phải đợi echo của dòng này xong mới gửi dòng kế, không gửi dồn.
- Bộ chấm kiểm tra chính xác các byte client gửi (đúng một `\n` cho mỗi dòng), `stdout` và mã thoát.
