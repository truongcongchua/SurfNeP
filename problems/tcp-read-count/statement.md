# Đọc phản hồi có đếm số dòng

Viết chương trình **client** chạy bằng:

```
./count_client <địa chỉ IP> <cổng>
```

Có hai cách để client biết **khi nào đã đọc đủ một phản hồi nhiều dòng**: kết thúc bằng một dòng đánh dấu (`END`,
bài *tcp-read-block*), hoặc **báo trước số dòng** ngay ở dòng đầu. Bài này luyện cách thứ hai, như `HISTORY` của đề thi
thử *Chuyển tiền* hay `110 FLIGHTS <k>` của bài tập lớn.

## Chương trình làm gì

1. Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát với mã **khác 0**.
2. Gửi đúng 8 byte `HISTORY\n`, **không gửi gì thêm** cho tới hết chương trình.
3. Đọc **dòng đầu tiên** của phản hồi và in nó ra `stdout` (kèm `\n`).
4. Nếu dòng đầu có dạng **`200 OK <k>`** (đúng chuỗi `200 OK `, rồi `k` là 1–4 chữ số thập phân, hết dòng): sau đó
   còn **đúng `k` dòng dữ liệu**. In từng dòng đó ra `stdout`, rồi dừng. `k` có thể bằng `0` (không có dòng dữ liệu).
5. Mọi dòng đầu khác (`401 NOT_LOGGED_IN`, `200 OK` không có số, `200 OK abc`, `200 OK 3 x`, `2000 OK 3`…) là **toàn bộ
   phản hồi**: dừng ngay, không đọc thêm.
6. `close` socket và thoát mã `0`. Nếu server đóng kết nối (hoặc reset) giữa chừng, in những dòng đã nhận được và thoát
   mã `0`.

Mỗi dòng in ra có đúng một `\n` ở cuối. Sau khi dừng client **không in thêm gì**, dù server có gửi tiếp dữ liệu.

## Ví dụ

Server trả lời:
```
200 OK 2
5000 100 2026-12-01
7000 250 2026-12-02
```
`stdout` của client: đúng 3 dòng trên. Nếu server trả `401 NOT_LOGGED_IN` thì `stdout` chỉ có dòng đó, và client thoát ngay dù
server chưa đóng kết nối.

## Ràng buộc
- Phản hồi có thể đến **cắt vụn** (từng byte; thậm chí `200 OK 1` đến trước, `2\n` đến sau thành `k = 12`) hoặc **dồn**
  nhiều dòng trong một lần `recv`. `k` tới 3000, mỗi dòng ≤ 1000 byte, kết thúc bằng `\n`.
- Dòng dữ liệu có thể *giống hệt* dòng đầu hay `END` (ví dụ `200 OK 3`, `END`): chúng vẫn chỉ là dữ liệu, được tính vào
  `k` như mọi dòng khác. Chỉ **dòng đầu** được hiểu theo dạng `200 OK <k>`.
- Đọc thừa là lỗi: nếu server gửi thêm dòng sau dòng thứ `k`, client không được in chúng.

## Bộ chấm kiểm tra
Bộ chấm dựng server giả, chạy chương trình của bạn, so `stdout` với những dòng đáng in, kiểm tra client chỉ gửi `HISTORY\n`
và thoát đúng lúc.

## Bẫy hay gặp
- Một lần `recv` **không** bằng một dòng, cũng không bằng cả phản hồi: phải ghép lại, tách dòng, giữ phần dư cho lần sau.
- Chỉ đọc số `k` khi đã có **đủ dòng đầu** (đã gặp `\n`). `200 OK 1` có thể mới là nửa dòng.
- Đừng đọc tới khi server đóng kết nối: server giữ kết nối mở, client phải dừng đúng sau dòng thứ `k`.
- Dòng dữ liệu bắt đầu bằng `200 OK` không có nghĩa là bắt đầu một khối mới.
