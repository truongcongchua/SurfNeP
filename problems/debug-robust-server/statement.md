# Debug 7a: Kho PUT/GET bị lỗi

Đây là bài **luyện debug**. Bạn nhận một chương trình đã viết sẵn, **biên dịch được và chạy được**, nhưng cho kết quả sai ở những
tình huống mạng thật. Nhiệm vụ: tự tìm và sửa lỗi cho tới khi bộ chấm báo AC.

Bài cặp: **Debug 7b: Client PUT/GET tệp bị lỗi**. Cặp chỉ xong khi cả hai bài đều AC.

## Báo cáo lỗi từ người dùng

> "Lưu file có byte 0x00 rồi tải về thì bị cụt hoặc có byte 0 thay vì dữ liệu."
> "Lưu đúng 65536 byte thì bị báo 400."
> "Client A gửi dở một PUT rồi đóng, client B vào gõ lệnh đầu tiên thì nhận phản hồi lạ."
> "Chạy khoảng 250 client rồi server không nhận ai nữa."
> "Sau khi kho đầy 100 tên, lệnh tiếp theo trên cùng kết nối bị hiểu sai."

**Code khung có 5 lỗi.** Server **iterative** nhưng có trạng thái dùng chung (kho, bộ đệm). Các lỗi lộ khi **dữ liệu nhị phân**, **kích thước biên**, **client đi giữa chừng** và **nhiều lượt kết nối**.

## Cách làm

1. Bấm **Tải bộ debug** ở đầu đề, giải nén, mở thư mục bằng VS Code (WSL). Biên dịch và chạy theo `CHAY.txt`.
2. Dùng các công cụ trong `tools/` để tạo đúng tình huống gây lỗi; thử cả chế độ "một bên lỗi" và "cả hai bên lỗi".
3. Tìm lỗi bằng gdb, ASan/TSan, `strace` hoặc `printf`; sửa từng lỗi một, mỗi lần sửa chạy lại để thấy lỗi kế.
4. Dán code đã sửa vào khung Code (hoặc **Mở file .c từ máy**), rồi **Nộp bài**.

Sau khi AC, tab **Lỗi đã cài** hiện đủ 5 lỗi, cách tìm ra và cách sửa.

---

## Yêu cầu đúng (đề gốc)

Nhiều giao thức trộn hai kiểu khung: **một dòng lệnh** có ghi độ dài, **theo sau là đúng từng ấy byte** dữ liệu
(HTTP có `Content-Length`; bài tập lớn có `PRINT` → `120 FILE <n>` + `n` byte). Bài này luyện đúng việc đó, ở phía server.

Viết server chạy bằng `./server <cổng>`, phục vụ **lần lượt từng client**. Server là một **kho** lưu các khối byte theo
tên, trong bộ nhớ. Kho được **dùng chung** cho mọi client và tồn tại tới khi server tắt (client sau thấy dữ liệu
client trước đã lưu).

## Giao thức

Dòng lệnh kết thúc bằng `\n` (bỏ một `\r` đứng ngay trước `\n` nếu có); các thành phần cách nhau đúng **một** dấu cách.
Tên lệnh phân biệt hoa thường.

| Lệnh | Phản hồi |
|---|---|
| `PUT <tên> <n>\n` rồi **đúng `n` byte** | `200 OK\n` (tên đã có thì **ghi đè**) |
| `GET <tên>\n` | `200 <n>\n` rồi **đúng `n` byte** của khối đã lưu; chưa có tên đó: `404 NOT_FOUND\n` |
| `QUIT\n` | `200 BYE\n`, rồi đóng kết nối |

- `<tên>`: 1–32 ký tự trong `A-Z a-z 0-9 . _ -`.
- `<n>`: 1–6 chữ số thập phân, giá trị `0 … 65536`. `n = 0` hợp lệ (khối rỗng; `GET` trả `200 0\n` và không có byte nào).
- Khối dữ liệu là **byte bất kỳ**: có thể chứa `\n`, `\r`, `\0`, thậm chí chứa cả những dòng trông như lệnh
  (`GET a\nQUIT\n`). **Không** được diễn giải nó như lệnh.
- Kho chứa tối đa **100 tên**. `PUT` một tên **mới** khi đã đủ 100 tên: server vẫn phải **đọc hết** `n` byte rồi trả
  `409 STORAGE_FULL\n` (không lưu). `PUT` ghi đè tên đã có vẫn được khi kho đầy.

## Lỗi

| Trường hợp | Phản hồi | Sau đó |
|---|---|---|
| Dòng lệnh không phải `PUT`/`GET`/`QUIT` (kể cả dòng trống), sai số thành phần (`GET`, `GET a b`, `QUIT x`), tên không hợp lệ ở `GET` | `400 BAD_REQUEST\n` | **giữ kết nối**, đọc lệnh tiếp |
| Dòng `PUT` sai dạng: thiếu/thừa thành phần, tên không hợp lệ, `n` không phải số 1–6 chữ số, hoặc `n > 65536` | `400 BAD_REQUEST\n` | **đóng kết nối** (không biết có bao nhiêu byte dữ liệu theo sau nên không đọc tiếp được) |

## Ví dụ

```
C: PUT a.txt 5\nhello          S: 200 OK\n
C: GET a.txt\n                 S: 200 5\nhello
C: PUT e 0\n                   S: 200 OK\n
C: GET e\n                     S: 200 0\n
C: GET zzz\n                   S: 404 NOT_FOUND\n
C: QUIT\n                      S: 200 BYE\n    (rồi đóng)
```

## Ràng buộc (test ẩn kiểm tra đúng các điều này)
- Dòng lệnh dài tối đa 100 byte. Dấu cách thừa (đầu dòng, cuối dòng, hai dấu cách liền nhau) tạo ra thành phần rỗng,
  và thành phần rỗng luôn là sai; tab không phải dấu cách.
- Dòng lệnh và dữ liệu có thể đến **cắt vụn** (từng byte), hoặc **dính nhau**: một lần gửi có thể chứa
  `PUT … n\n`, toàn bộ `n` byte, rồi `GET …\n` kế tiếp; một dòng `PUT` có thể đến trước, dữ liệu đến sau.
- Dữ liệu `n` byte có thể dài **65536 byte** (lớn hơn bộ đệm `recv` thông thường): phải lặp `recv` cho đến khi đủ.
- Client có thể đóng (hoặc `shutdown`) giữa chừng dòng lệnh hay giữa khối dữ liệu: khối **chưa nhận đủ không được lưu**,
  giá trị cũ của tên đó giữ nguyên; server `close` socket và phục vụ client kế.
- Dữ liệu thừa của client này không lọt sang client sau. Chương trình chạy với giới hạn 256 file descriptor;
  bộ chấm cho 300 client lần lượt. Client không gửi gì sau `QUIT`.

## Bài khởi động
- *tcp-line-server*: nhận từng dòng lệnh, trả lời từng dòng, dù dòng bị cắt hay dính nhau.
- *length-prefix*: nhận đủ một khối biết trước độ dài (ở đây dòng lệnh nằm trước, độ dài là chữ).

## Bẫy hay gặp
- Sau khi đọc dòng `PUT`, phần dư trong bộ đệm `recv` chính là **đầu của khối dữ liệu** (hoặc cả khối, và cả lệnh kế
  tiếp). Đừng vứt nó đi, đừng đọc lại từ socket thay vì từ bộ đệm.
- Không dùng `strtok`/`strlen`/`sscanf("%s")` trên cả vùng nhận: dữ liệu chứa `\0` và `\n`.
- `PUT` bị từ chối vì kho đầy vẫn phải **tiêu thụ** `n` byte, nếu không dữ liệu sẽ bị hiểu thành lệnh.
- Một khối chưa nhận đủ thì chưa được ghi đè khối cũ: giữ dữ liệu mới ở vùng tạm tới khi đủ.
