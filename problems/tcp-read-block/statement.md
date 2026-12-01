# Đọc phản hồi nhiều dòng tới END

Viết chương trình **client** chạy bằng:

```
./block_client <địa chỉ IP> <cổng>
```

Nhiều giao thức (POP3, FTP, và đề thi thử *Đặt hàng*) có phản hồi **gồm nhiều dòng**, kết thúc bằng một dòng đánh
dấu. Bài này chỉ luyện đúng việc đó: gửi một lệnh, rồi đọc cho đủ phản hồi.

## Chương trình làm gì

1. Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát với mã **khác 0**.
2. Gửi đúng 5 byte `LIST\n`, **không gửi gì thêm** cho tới hết chương trình.
3. Đọc **dòng đầu tiên** của phản hồi và in nó ra `stdout` (kèm `\n`).
4. Nếu dòng đầu **bắt đầu bằng `200`**: đây là phản hồi thành công, còn các dòng dữ liệu theo sau. In từng dòng
   ra `stdout` cho tới và **gồm cả** dòng `END` (dòng mà *toàn bộ nội dung* là `END`), rồi dừng.
5. Nếu dòng đầu **không** bắt đầu bằng `200` (ví dụ `401 NOT_LOGGED_IN`): đó là toàn bộ phản hồi. Dừng ngay,
   **không chờ `END`**.
6. `close` socket và thoát mã `0`. Nếu server đóng kết nối (hoặc reset) giữa chừng, in những dòng đã nhận được và
   thoát mã `0`.

Mỗi dòng in ra có đúng một `\n` ở cuối. Sau khi dừng (sau `END`, hoặc sau dòng lỗi) client **không in thêm gì**,
dù server có gửi tiếp dữ liệu.

## Ví dụ

Server trả lời:
```
200 OK
P01|Mouse|100000|10
P02|Keyboard|200000|20
END
```
`stdout` của client: đúng 4 dòng trên. Nếu server trả lời `401 NOT_LOGGED_IN` thì `stdout` chỉ có dòng đó, và
client thoát ngay dù server chưa đóng kết nối.

## Ràng buộc
- Phản hồi có thể đến **cắt vụn** (từng byte, `END` bị cắt đôi thành `EN` + `D\n`) hoặc **dồn** nhiều dòng trong
  một lần `recv`; có thể dài tới vài nghìn dòng. Mỗi dòng ≤ 1000 byte, kết thúc bằng `\n`.
- Dòng dữ liệu có thể *chứa* hay *bắt đầu bằng* chữ `END` (ví dụ `ENDING|Mouse|1|1`): chỉ dòng **đúng bằng** `END`
  mới kết thúc phản hồi. Chữ `200` chỉ xét ở **dòng đầu**.

## Bộ chấm kiểm tra
Bộ chấm dựng server giả, chạy chương trình của bạn, so `stdout` với những dòng đáng in, kiểm tra client chỉ gửi
`LIST\n` và thoát đúng lúc.

## Bẫy hay gặp
- Một lần `recv` **không** bằng một dòng, cũng không bằng cả phản hồi. Phải ghép các lần `recv` lại, tách dòng, giữ
  phần dư (chưa đủ một dòng) cho lần `recv` kế tiếp. Dòng thứ hai thường đã nằm sẵn trong bộ đệm của lần `recv`
  đầu: đừng vứt nó đi.
- Dùng `strcmp(line, "END") == 0`, không dùng `strncmp(line, "END", 3)` hay `strstr`.
- Đọc đến EOF thì bị treo: server không đóng kết nối sau `END`.

## Vì sao có bài này
Client của đề thi thử đọc nhiều phản hồi liên tiếp trên một kết nối, trong đó chỉ `LIST` có nhiều dòng. Bài này tách
riêng kỹ năng khó nhất của nó: *biết khi nào đã đọc đủ một phản hồi*.
