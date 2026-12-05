# Server trả lời từng dòng lệnh

Mọi server trong đề thi (đặt hàng, ngân hàng, thư viện…) đều bắt đầu từ cùng một việc: **nhận từng dòng lệnh
từ luồng byte và trả lời đúng từng dòng**, dù các lệnh đến cắt vụn hay dính nhau. Bài này chỉ luyện đúng việc đó, chưa
có nghiệp vụ, chưa có đa client.

Viết server chạy bằng `./server <cổng>`, phục vụ **lần lượt từng client** (xong client này mới `accept` client kế).
Không cần `select`, `fork` hay luồng.

## Giao thức

Mỗi yêu cầu là một **dòng** kết thúc bằng `\n`. Với mỗi dòng hoàn chỉnh nhận được (bỏ **một** ký tự `\r` đứng ngay
trước `\n` nếu có), server trả lời **đúng một dòng**:

| Dòng nhận được | Server trả lời |
|---|---|
| Đúng `QUIT` | `BYE\n`, rồi đóng kết nối với client đó |
| Bất kỳ dòng nào khác (kể cả dòng trống) | `<k> <nội dung viết hoa>\n` |

- `k` là **số thứ tự** của dòng trong kết nối hiện tại, bắt đầu từ `1`. Dòng `QUIT` không được đánh số. Kết nối mới
  đếm lại từ `1`.
- Nội dung viết hoa: chữ cái ASCII `a`–`z` đổi thành `A`–`Z`, mọi byte khác giữ nguyên.
- Dòng trống cho `<k> ` (số, một dấu cách, hết dòng).
- `QUIT` phân biệt hoa thường; `quit`, `QUIT ` hay ` QUIT` chỉ là dòng thường.

## Ví dụ

```
C: hello world\n          S: 1 HELLO WORLD\n
C: Ab1\r\n                S: 2 AB1\n
C: \n                     S: 3 \n
C: QUIT\n                 S: BYE\n    (rồi đóng)
```

## Ràng buộc (test ẩn kiểm tra đúng các điều này)
- Mỗi dòng dài tối đa 1000 byte (không tính `\n`); không chứa byte `0x00`; có thể chứa byte ≥ `0x80` và `\r` ở giữa dòng.
- Một lệnh có thể đến **cắt vụn** (từng byte, `\r` và `\n` ở hai lần gửi khác nhau), hoặc **hàng trăm lệnh dính
  nhau** trong một lần gửi. Phải trả lời đủ và đúng thứ tự.
- Byte nằm sau dòng `QUIT` (trong cùng lần gửi) bị bỏ qua và **không** được đếm sang client sau.
- Client đóng kết nối (kể cả `shutdown` chiều gửi, hoặc reset khi server không còn gì để gửi) khi đang gửi dở một
  dòng chưa có `\n`: dòng dở đó bị **bỏ**, không trả lời; server `close` socket và phục vụ client kế.
- Dữ liệu thừa của client này **không** được lọt sang client sau. Chương trình chạy với giới hạn 256 file
  descriptor; bộ chấm cho 300 client lần lượt.

## Bài khởi động / bài kế tiếp
- *tcp-recv-line*: hàm tách dòng. Bài này đặt nó vào một server hoàn chỉnh.
- Sau bài này: *select-line-len* (cùng việc nhưng nhiều client cùng lúc, mỗi client một bộ đệm).

## Bẫy hay gặp
- Một lần `recv` **không** bằng một dòng: có thể là nửa dòng, một dòng, hoặc nhiều dòng. Phải lặp: tìm `\n` trong bộ
  đệm, xử lý từng dòng, giữ phần dư cho lần `recv` kế tiếp.
- Bộ đệm `static`/toàn cục dùng cho `recv_line` phải được **làm sạch khi sang client mới**, nếu không dữ liệu thừa của
  client trước lọt sang client sau.
- Chỉ xử lý dòng đầu tiên của mỗi lần `recv` là lỗi kinh điển (mất các dòng dính phía sau).
