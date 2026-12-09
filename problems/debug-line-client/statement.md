# Debug 2b: Client đọc danh sách tới END bị lỗi

Đây là bài **luyện debug**. Bạn nhận một client đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai
ở những tình huống mạng thật (dữ liệu đến cắt vụn, dòng dài…). Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 2a: Server trả lời lệnh theo dòng bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Yêu cầu đúng của client

Chạy bằng `./client <địa chỉ IP> <cổng>`.

1. Kết nối TCP tới server (`inet_addr`, `connect`). Không kết nối được: in lỗi ra `stderr`, thoát với mã **khác 0**.
2. Gửi đúng 5 byte `LIST\n`, **không gửi gì thêm** cho tới hết chương trình.
3. Đọc **dòng đầu tiên** của phản hồi và in ra `stdout` (kèm `\n`).
4. Nếu dòng đầu **bắt đầu bằng `200`**: còn các dòng dữ liệu theo sau. In từng dòng cho tới và **gồm cả** dòng `END`
   (dòng mà *toàn bộ nội dung* là `END`), rồi dừng.
5. Nếu dòng đầu **không** bắt đầu bằng `200` (ví dụ `401 NOT_LOGGED_IN`): đó là toàn bộ phản hồi. Dừng ngay,
   **không chờ `END`**.
6. `close` socket và thoát mã `0`. Server đóng kết nối (hoặc reset) giữa chừng: in những dòng **đã nhận đủ** rồi thoát mã `0`.

Mỗi dòng in ra có đúng một `\n` ở cuối. Sau khi dừng, client **không in thêm gì**, dù server có gửi tiếp.

## Ví dụ

Server trả lời:
```
200 OK
P01|Mouse|100000|10
P02|Keyboard|200000|20
END
```
`stdout` của client: đúng 4 dòng trên. Nếu server trả lời `401 NOT_LOGGED_IN` thì `stdout` chỉ có dòng đó.

## Báo cáo lỗi từ người dùng

> "Tôi chạy với server ở máy mình thì ổn. Server của nhóm khác (gửi từng khúc nhỏ) thì client dừng sớm hoặc in sai."
> "Có danh mục sản phẩm mà phần mô tả dài thì in ra bị cụt, mất cả dòng."
> "Danh mục có sản phẩm tên 'ENDING...' thì client dừng ngay tại đó, thiếu hết các dòng sau."

**Code khung có 4 lỗi.** Cả bốn đều **không lộ** khi chạy với server ở máy bạn (phản hồi nhỏ, đến nguyên một lần).
Chúng chỉ lộ khi dữ liệu đến thành nhiều mảnh, có dòng dài, hoặc có dòng trông giống `END`.
Hãy tự tạo tình huống đó (xem `tools/slow_server.py` trong bộ tải về).

## Cách làm

1. Bấm **Tải bộ debug**, giải nén, mở bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Chạy client với `server.c` (bản trong zip) và với `tools/slow_server.py` (gửi từng mảnh nhỏ).
3. Tìm lỗi bằng gdb (`break` sau `recv`, `print buffered_len`, `print buffer`), hoặc `printf` trạng thái từng vòng.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

## Ràng buộc và bộ chấm kiểm tra
- Phản hồi có thể đến **cắt vụn** (từng byte, `END` bị cắt đôi thành `EN` + `D\n`) hoặc **dồn** nhiều dòng trong một lần `recv`;
  có thể dài tới vài nghìn dòng. Mỗi dòng ≤ 1000 byte, kết thúc bằng `\n`.
- Dòng dữ liệu có thể *chứa* hay *bắt đầu bằng* chữ `END` (ví dụ `ENDING|Mouse|1|1`): chỉ dòng **đúng bằng** `END` mới kết thúc.
  Chữ `200` chỉ xét ở **dòng đầu**.
- Bộ chấm kiểm tra `stdout`, các byte client gửi, và thoát đúng lúc.
