# Xử lý lệnh ngân hàng (chưa có mạng)

Bài khởi động cho đề thi thử 5 (`mock-bank-tcp`, `mock-bank-client`). Ở đề thi thật bạn phải làm **cùng lúc** ba việc:
(1) quản lý nhiều client, (2) đọc lệnh từ luồng TCP, (3) xử lý logic ngân hàng. Bài này tách riêng việc (3): đọc lệnh từ
**stdin**, ghi phản hồi ra **stdout**, **một phiên duy nhất**, chưa có socket.

Chương trình đọc stdin từng dòng cho tới hết dữ liệu (hoặc tới khi gặp `QUIT`). Việc đầu tiên là in `200 OK` (lời chào).
Sau đó mỗi dòng lệnh in ra phản hồi tương ứng.

| Số tài khoản | PIN | Số dư ban đầu |
|---|---|---|
| `1001` | `1111` | 5000000 |
| `1002` | `2222` | 3000000 |
| `1003` | `3333` | 1000000 |
| `1004` | `4444` | 0 |
| `1005` | `5555` | 200000 |

## Lệnh

| Lệnh | Phản hồi thành công |
|---|---|
| `LOGIN <số tài khoản> <PIN>` | `200 OK` |
| `BALANCE` | `200 OK <số dư>` |
| `TRANSFER <tài khoản nhận> <số tiền>` | `200 OK <số dư mới của người gửi>`; người nhận được cộng đúng số tiền đó |
| `HISTORY` | `200 OK <k>`, rồi **đúng k dòng** giao dịch, **mới nhất trước** (không có dòng `END`) |
| `QUIT` | `200 OK`, rồi thoát chương trình (bỏ qua các dòng còn lại) |

`BALANCE`, `TRANSFER`, `HISTORY` chỉ dùng được sau khi đăng nhập. Mỗi dòng của `HISTORY` có dạng `OUT|<tài khoản nhận>|<số tiền>`
(tiền đi) hoặc `IN|<tài khoản gửi>|<số tiền>` (tiền đến); chỉ ghi các lần chuyển **thành công**. Mỗi tài khoản chỉ giữ
**10 giao dịch gần nhất** (tính chung tiền đi và tiền đến), nên `0 ≤ k ≤ 10`. Chưa có giao dịch nào thì phản hồi là đúng một dòng `200 OK 0`.

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `400 BAD_REQUEST` | Lệnh không tồn tại, dòng trống, sai số thành phần, số tiền không hợp lệ |
| `401 NOT_LOGGED_IN` | `BALANCE` / `TRANSFER` / `HISTORY` khi chưa đăng nhập |
| `403 INVALID_ACCOUNT` | `LOGIN` sai số tài khoản hoặc sai PIN |
| `404 ACCOUNT_NOT_FOUND` | `TRANSFER` tới tài khoản không tồn tại |
| `409 SAME_ACCOUNT` | `TRANSFER` cho chính tài khoản đang đăng nhập |
| `409 INSUFFICIENT_FUNDS` | Số tiền lớn hơn số dư hiện tại |

Thứ tự kiểm tra của `TRANSFER`: `400` → `401` → `404` → `409 SAME_ACCOUNT` → `409 INSUFFICIENT_FUNDS`. Lỗi thì **không** thay đổi dữ liệu.

## Ràng buộc
- Các thành phần cách nhau bằng dấu cách (test không dùng nhiều dấu cách liền nhau hay tab). Tên lệnh, số tài khoản, PIN
  phân biệt hoa thường và phải khớp **cả chuỗi** (`10` không khớp `1001`, `11111` không khớp PIN `1111`).
- Số tiền hợp lệ: 1–9 chữ số thập phân, **giá trị ≥ 1**, cho phép số 0 đứng đầu (`007`). Chuyển đúng bằng số dư là hợp lệ.
  `0`, `-5`, `1x`, `1.5`, `1000000000` (10 chữ số) là `400`.
- `LOGIN` sai không đổi trạng thái đăng nhập hiện có; `LOGIN` đúng khi đã đăng nhập thì đổi tài khoản.
- `QUIT` dùng được khi chưa đăng nhập; `QUIT x`, `BALANCE x`... (thừa thành phần) là `400`.
- Dòng rỗng là `400 BAD_REQUEST`. Dòng có thể kết thúc bằng `\r\n` (bỏ đúng một `\r`), dòng cuối có thể không có `\n`.
  Mỗi dòng tối đa 1000 byte. Hết dữ liệu mà không có `QUIT` thì kết thúc bình thường, không in thêm gì.
- Số dư dùng `long long` (tổng tiền không đổi nhưng một tài khoản có thể nhận nhiều lần).

## Ví dụ

```
(chương trình in)   200 OK
stdin: LOGIN 1001 1111              in: 200 OK
stdin: BALANCE                      in: 200 OK 5000000
stdin: TRANSFER 1002 1500000        in: 200 OK 3500000
stdin: TRANSFER 1003 9000000        in: 409 INSUFFICIENT_FUNDS
stdin: HISTORY                      in: 200 OK 1
                                        OUT|1002|1500000
stdin: QUIT                         in: 200 OK
```

## Gợi ý
- Lưu lịch sử mỗi tài khoản bằng mảng 10 chuỗi; khi đã đầy thì `memmove` dồn lên rồi thêm vào cuối (hoặc dùng bộ đệm vòng).
  In ra theo thứ tự **ngược** (mới nhất trước).
- Một lệnh `TRANSFER` thành công ghi **hai** dòng lịch sử (một cho người gửi `OUT`, một cho người nhận `IN`).
- Kiểm số tiền bằng vòng `for` từng ký tự trước khi `atol`; đừng dùng `atoi` để kiểm tra hợp lệ.
