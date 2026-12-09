# Debug 2a: Server trả lời lệnh theo dòng bị lỗi

Đây là bài **luyện debug**. Bạn nhận một server đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai
ở những tình huống mạng thật (lệnh đến cắt vụn, dính nhau, client đi giữa chừng). Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 2b: Client đọc danh sách tới END bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Yêu cầu đúng của server

Chạy bằng `./server <cổng>`, phục vụ **lần lượt từng client** (xong client này mới `accept` client kế).

Mỗi yêu cầu là một **dòng** kết thúc bằng `\n`. Với mỗi dòng hoàn chỉnh (bỏ **một** ký tự `\r` đứng ngay trước `\n` nếu có),
server trả lời như sau. Danh mục cố định gồm 3 sản phẩm:

| id | tên | giá | số lượng |
|---|---|---|---|
| `P01` | `Mouse` | `100000` | `10` |
| `P02` | `Keyboard` | `200000` | `20` |
| `P03` | `Monitor` | `2000000` | `5` |

| Dòng nhận được | Server trả lời |
|---|---|
| Đúng `LIST` | `200 OK\n`, rồi mỗi sản phẩm một dòng `id\|tên\|giá\|số lượng\n`, rồi `END\n` |
| Đúng `GET <id>` (một dấu cách, `<id>` không rỗng, không chứa dấu cách) và `<id>` có trong danh mục | `200 OK id\|tên\|giá\|số lượng\n` |
| Đúng `GET <id>` nhưng `<id>` không có trong danh mục | `404 NOT_FOUND\n` |
| Đúng `QUIT` | `BYE\n`, rồi đóng kết nối với client đó |
| Mọi dòng khác (kể cả dòng trống) | `400 BAD_REQUEST\n` |

Phân biệt hoa thường; dấu cách thừa đầu/cuối/giữa, `LIST x`, `GET`, `GET ` (id rỗng), `GET P01 x`… đều là `400`.

## Ví dụ

```
C: LIST\n         S: 200 OK\nP01|Mouse|100000|10\nP02|Keyboard|200000|20\nP03|Monitor|2000000|5\nEND\n
C: GET P02\n      S: 200 OK P02|Keyboard|200000|20\n
C: GET P99\n      S: 404 NOT_FOUND\n
C: hello\n        S: 400 BAD_REQUEST\n
C: QUIT\n         S: BYE\n     (rồi đóng)
```

## Báo cáo lỗi từ người dùng

> "Tôi gõ từng chữ bằng tay vào `nc` thì ổn, nhưng một chương trình khác gửi lệnh theo từng khúc thì server trả lời lung tung."
> "Có lúc server chết hẳn (Segmentation fault) khi client gửi chưa xong một lệnh rồi ngắt."
> "Gửi 'GET  P01' (hai dấu cách) mà server vẫn trả sản phẩm, đề thì bảo lỗi."
> "Dùng một lúc, có lệnh ngắn đứng sau lệnh dài thì server trả thêm phản hồi `400` không ai gửi."

**Code khung có 4 lỗi.** Cả bốn đều **không lộ** khi bạn gõ từng lệnh bằng `nc` trên cùng máy. Chúng chỉ lộ khi lệnh đến
thành nhiều mảnh, client đi giữa chừng, hoặc lệnh có định dạng lạ. Hãy tự tạo các tình huống đó (xem `tools/` trong bộ tải về).

## Cách làm

1. Bấm **Tải bộ debug**, giải nén, mở bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng `tools/send_raw.py` để gửi dữ liệu theo từng mảnh, dở dang, hoặc dính nhau; thử cả với `client.c` đi kèm.
3. Tìm lỗi bằng gdb (`bt` khi bị Segmentation fault, `watch`/`print` bộ đệm), ASan, hoặc `printf` trạng thái từng vòng.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài tối đa 1000 byte (không tính `\n`), không chứa byte `0x00`; có thể chứa byte ≥ `0x80`.
- Lệnh có thể đến **cắt vụn** (từng byte, `\r` và `\n` ở hai lần gửi khác nhau), hoặc **hàng trăm lệnh dính nhau** trong một lần gửi.
- Client đóng kết nối (kể cả `shutdown` chiều gửi, hoặc reset) khi đang gửi dở một dòng chưa có `\n`: dòng dở đó bị **bỏ**,
  không trả lời; server `close` socket và phục vụ client kế. Dữ liệu thừa của client này **không** được lọt sang client sau.
- Byte nằm sau dòng `QUIT` trong cùng lần gửi bị bỏ qua.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 client lần lượt.
