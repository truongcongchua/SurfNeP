# Bảng tin chung đa luồng

Viết server `./server <cổng>` giữ **một bảng tin duy nhất dùng chung cho mọi client**: client đăng tin, đọc tin theo số thứ tự, hỏi số tin và
xem các tin mới nhất. Mỗi client được phục vụ trong **một luồng riêng** (`pthread_create` + `pthread_detach`). **Không được dùng:** `fork`, `select`, `poll`, `epoll`.
Bảng tin nằm trong **bộ nhớ** (mảng toàn cục), mất khi server khởi động lại; không dùng tệp.

> `thread-visit-counter` có một con số dùng chung. Ở đây dữ liệu chung gồm **một mảng và một bộ đếm** phải thay đổi cùng nhau, và có
> thao tác **đọc nhiều dòng một lúc** (`LAST`) cần một ảnh chụp nhất quán. Đây là dạng đề server có dữ liệu chung mà đề thi hay ra.

## Lệnh (mỗi lệnh là một dòng kết thúc bằng `\n`, bỏ `\r` cuối dòng)

| Lệnh | Phản hồi |
|---|---|
| `POST <text>` | `OK <id>`: ghi tin vào cuối bảng; `id` là số thứ tự của tin (1, 2, 3, … liên tục theo thứ tự các lần `POST` thành công của mọi client) |
| `GET <id>` | `MSG <id> <text>` |
| `COUNT` | `COUNT <số tin hiện có>` |
| `LAST <k>` | `OK <m>` với `m = min(k, số tin)`, rồi **đúng m dòng** `<id> <text>`, **mới nhất trước** (id giảm dần, liên tiếp) |
| `QUIT` | `BYE` rồi đóng kết nối |

`<text>` là **phần còn lại của dòng sau đúng một dấu cách** của `POST ` (giữ nguyên dấu cách bên trong, ở đầu và cuối), dài **1 đến 100 ký tự**.

## Mã lỗi

| Phản hồi | Trường hợp |
|---|---|
| `ERR BAD` | Lệnh không tồn tại (kể cả dòng rỗng, chữ thường, thừa/thiếu tham số); `POST` với `<text>` rỗng hoặc dài quá 100 ký tự; `GET <id>` mà `<id>` không phải 1–6 chữ số thập phân; `LAST <k>` mà `<k>` không phải 1–4 chữ số hoặc `k = 0` |
| `ERR NOT_FOUND` | `GET <id>` với `id = 0` hoặc `id` lớn hơn số tin hiện có |
| `ERR FULL` | `POST` khi bảng đã có đủ **1000 tin** (bảng không đổi) |

Số có số 0 đứng đầu hợp lệ (`GET 0001` = `GET 1`, `LAST 0003` = `LAST 3`).

## Ví dụ

```
A: POST xin chao            A ← OK 1
B: POST hello world         B ← OK 2
A: GET 2                    A ← MSG 2 hello world
B: COUNT                    B ← COUNT 2
A: LAST 5                   A ← OK 2
                                2 hello world
                                1 xin chao
B: GET 3                    B ← ERR NOT_FOUND
```

## Ràng buộc và bộ chấm kiểm tra
- Dòng dài tối đa 300 byte, không chứa byte `0x00`. Tối đa 50 client cùng lúc. Lệnh phân biệt hoa thường và khớp nguyên dòng.
- 30 client có thể gửi dồn 25 `POST` mỗi client cùng lúc: các `id` trả về phải là đúng 750 số **khác nhau** `1 … 750`, và `GET` của mỗi `id` phải ra đúng tin của người đăng.
- Trong khi nhiều client đang `POST`, một client gọi `LAST 20` liên tục: mỗi khối trả về phải là các `id` **liên tiếp** giảm dần và mỗi văn bản khớp đúng `id` của nó.
- Một client yêu cầu `LAST 9999` nhiều lần mà **không đọc** phản hồi (bộ đệm gửi đầy, `send` bị chặn) không được làm các client khác bị chặn:
  **đừng gọi `send` khi đang giữ khóa.**
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 phiên liên tiếp (POST rồi QUIT / đóng / RST).

## Bẫy hay gặp
- **Hai bước không tách rời**: "ghi vào `msgs[nmsg]`" rồi "tăng `nmsg`". Hai luồng chen nhau → cùng ghi vào một ô, id trùng hoặc ô trống. Phải khóa **cả hai bước** bằng mutex.
- Mutex là biến **toàn cục** (mọi luồng dùng chung một ổ), không khai báo trong hàm.
- Giữ khóa lúc `send` (client chậm làm kẹt cả server). Cách đúng: dựng toàn bộ khối phản hồi vào bộ đệm **trong vùng khóa**, mở khóa, rồi mới `send`.
- Bộ đệm nhận dòng là **biến cục bộ của hàm luồng**, không phải biến toàn cục (các luồng sẽ đè lên nhau).
- Lạc `id` khi `LAST`: `id` của phần tử thứ `i` (từ mới nhất) là `nmsg - i`, vị trí trong mảng là `id - 1`.

## Gợi ý
- Mảng `char msgs[1000][101]`, bộ đếm `int nmsg`, `pthread_mutex_t lock` đều toàn cục. `POST`: khóa → kiểm tra đầy → `strcpy(msgs[nmsg], text)` → `id = ++nmsg` → mở khóa → gửi `OK id`.
- `LAST`: cấp phát bộ đệm lớn (≈ `1000 * 120` byte), khóa, `sprintf` từng dòng vào bộ đệm, mở khóa, `send` một lần, `free`.
- Kiểm `<id>`, `<k>` bằng vòng `for` kiểm tra từng ký tự `0–9` và độ dài; đừng dùng `atoi` để kiểm tra hợp lệ.
