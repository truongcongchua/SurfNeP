# Debug 3b: Client chạy kịch bản đăng nhập bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 3a: Server tài khoản bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Kịch bản viết trên Windows thì server báo lỗi lệnh, hoặc output có ký tự lạ ở cuối mỗi dòng."
> "Dòng trống và dòng chú thích trong kịch bản cũng bị gửi lên server, nhận về 999 UNKNOWN ERROR."
> "Server đầy (500 FULL) mà client vẫn gửi hết kịch bản."
> "Kịch bản có 'QUIT now' (lệnh sai) mà client dừng luôn ở đó."
> "Lệnh dài hơn khoảng 30 ký tự bị tách làm hai lệnh."

**Code khung có 5 lỗi.** Bốn lỗi đầu lộ ra khi đổi **dữ liệu kịch bản** (kiểu xuống dòng, chú thích, lệnh dài, lệnh giống QUIT). Dùng `fake_auth_server.py` để xem chính xác byte client gửi.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 5 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Viết client chạy bằng:

```
./client <địa chỉ IP> <cổng> <tệp kịch bản>
```

Server là server tài khoản của bài cặp (lời chào `100 OK WELCOME` hoặc `500 FULL`, rồi mỗi lệnh một dòng phản hồi). Client **đọc các lệnh từ tệp kịch bản**,
gửi lần lượt và in kết quả.

## Chương trình làm gì

1. Mở **tệp kịch bản trước**. Không mở được: `perror`, thoát với mã **khác 0**, **không** kết nối tới server.
2. Kết nối TCP tới server. Không kết nối được: `perror`, thoát mã khác 0.
3. Đọc **dòng chào** và in `* <dòng chào>`. Nếu dòng chào **không bắt đầu bằng `100`** (vd `500 FULL`): `close`, thoát mã `0`, **không** gửi gì. Server đóng kết nối trước khi chào: thoát mã `0`.
4. Với mỗi dòng của kịch bản, theo thứ tự:
   - bỏ `\r` và `\n` ở cuối dòng (tệp có thể kiểu Windows); dòng cuối có thể không có `\n`;
   - **bỏ qua** dòng trống và dòng **bắt đầu bằng `#`** (chú thích); dấu cách đầu/cuối/giữa các dòng khác giữ **nguyên văn**;
   - gửi dòng đó kèm đúng **một** `\n`; đọc **đúng một dòng** phản hồi; in `<lệnh> -> <phản hồi>`;
   - nếu dòng lệnh **đúng bằng `QUIT`**: dừng, không đọc tiếp kịch bản.
5. Hết kịch bản (hoặc server đóng kết nối giữa chừng): `close`, thoát mã `0`, chỉ in những gì đã nhận đủ.

## Ví dụ

Kịch bản:
```
# dang nhap
LOGIN an 1234
WHOAMI

QUIT
```
`stdout`:
```
* 100 OK WELCOME
LOGIN an 1234 -> 100 OK an
WHOAMI -> 100 OK an
QUIT -> 100 OK
```

## Ràng buộc
- Mỗi dòng của kịch bản ≤ 1000 byte. Phản hồi có thể đến cắt vụn (từng byte); chưa đủ dòng thì chưa gửi lệnh kế.
- `QUIT now`, `quit`, `QUIT ` không phải `QUIT`: vẫn tiếp tục kịch bản.
- Phản hồi có thể chứa `%` hay `\`: in nguyên văn.
