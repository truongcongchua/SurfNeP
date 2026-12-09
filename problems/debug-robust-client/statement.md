# Debug 7b: Client PUT/GET tệp bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 7a: Kho PUT/GET bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "File văn bản nhỏ thì ổn, file ảnh hay file có byte 0 thì tải về bị hỏng hoặc cụt."
> "File lớn (vài chục KB) thì client chỉ nhận được một phần và dừng."
> "Có file thì client chỉ gửi đúng 1 byte rồi báo thành công nhưng nội dung sai."
> "Lệnh GET của server trả dữ liệu ngay cùng dòng đầu thì client mất phần đầu của dữ liệu."

**Code khung có 4 lỗi.** Các lỗi đều là **xử lý khối byte có độ dài**: đọc tệp, gửi nhị phân, nhận đủ n byte, giữ phần dư trong bộ đệm.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 4 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Viết client chạy bằng:

```
./client <địa chỉ IP> <cổng> <tên> <tệp>
```

Client lưu **nội dung tệp** lên kho PUT/GET của bài cặp dưới `<tên>`, tải lại bằng `GET`, ghi dữ liệu nhận được ra **stdout** (nguyên vẹn từng byte), rồi thoát.
Giao thức: `PUT <tên> <n>\n` rồi đúng `n` byte → `200 OK\n`; `GET <tên>\n` → `200 <n>\n` rồi đúng `n` byte (hoặc `404 NOT_FOUND\n`); `QUIT\n` → `200 BYE\n`.

## Chương trình làm gì

1. Đọc **toàn bộ tệp** (nhị phân, ≤ 65536 byte) **trước khi kết nối**. Không mở được tệp, hoặc tệp **dài hơn 65536 byte**: in lỗi ra `stderr`, thoát mã **khác 0**, **không** kết nối.
2. Kết nối TCP. Không kết nối được: `perror`, thoát mã khác 0.
3. Gửi `PUT <tên> <n>\n` rồi đủ `n` byte (tệp rỗng thì `n = 0` và không có byte dữ liệu). Đọc một dòng phản hồi: khác `200 OK` thì in lỗi ra `stderr`, thoát mã 1, **không** gửi gì thêm.
4. Gửi `GET <tên>\n`. Phản hồi `200 <n>` thì nhận **đủ `n` byte** (có thể đến cắt vụn, hay đi cùng dòng đầu trong một lần `recv`) và `fwrite` ra stdout. Phản hồi khác `200`, hoặc server đóng trước khi đủ `n` byte: in lỗi ra `stderr`, thoát mã 1.
5. Gửi `QUIT\n`, đọc phản hồi, `close`, thoát mã `0`. Stdout chỉ chứa dữ liệu của `GET`.

## Ràng buộc
- Dữ liệu là byte bất kỳ (kể cả `0x00`, `\n`, và những dòng trông như lệnh): không được diễn giải.
- Phải gửi đủ cả `n` byte và đọc đủ cả `n` byte, kể cả `n = 65536` (lớn hơn một lần `send`/`recv` thông thường).
- Dòng `200 <n>` và phần đầu của dữ liệu có thể đến trong **cùng một lần `recv`**: không được bỏ phần dữ liệu đã nhận.
