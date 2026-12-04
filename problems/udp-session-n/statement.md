# UDP server quản lý phiên của tối đa N client

> Bước đệm trước `mock-clinic-udp`. Với UDP **không có `accept`**, không có "kết nối đến" hay "kết nối đóng": một "client" chỉ là một
> **địa chỉ nguồn (IP + cổng)** mà server thấy trong `recvfrom`. Muốn giới hạn tối đa N client thì server phải **tự lập bảng phiên**
> và tự quyết định khi nào một phiên bắt đầu (`HELLO`) và kết thúc (`BYE`).

Viết server chạy bằng `./server <cổng> <N>` (1 ≤ N ≤ 50). Mỗi **datagram** là một lệnh (văn bản, không cần `\n`), server trả lời bằng
**đúng một datagram** gửi về **đúng địa chỉ đã gửi lệnh** (`sendto` với địa chỉ lấy từ `recvfrom`). Một tiến trình, một luồng là đủ.

## Lệnh

| Datagram | Điều kiện | Phản hồi |
|---|---|---|
| `HELLO` | địa chỉ chưa có phiên, còn chỗ | `WELCOME <số chỗ>`: tạo phiên; số chỗ là **số nhỏ nhất** trong `1 … N` chưa có phiên nào giữ |
| `HELLO` | địa chỉ chưa có phiên, đã đủ N phiên | `FULL` (không tạo phiên) |
| `HELLO` | địa chỉ đã có phiên | `ERR ALREADY` (giữ nguyên phiên cũ) |
| `SAY <text>` | đã có phiên | `ECHO <text>` (`<text>` là phần sau `SAY ` và có thể rỗng: `SAY ` → `ECHO `) |
| `COUNT` | đã có phiên | `COUNT <số phiên đang có>` |
| `BYE` | đã có phiên | `GOODBYE`, xoá phiên, trả chỗ |
| `SAY …`, `COUNT`, `BYE` | chưa có phiên | `ERR NOT_REGISTERED` |
| bất cứ thứ gì khác (kể cả datagram rỗng, `say x`, `COUNT `, `SAY` không có dấu cách) | mọi trường hợp | `ERR UNKNOWN` |

- Nếu datagram kết thúc bằng `\n` hay `\r\n` thì **bỏ** ký tự xuống dòng đó trước khi xử lý (một số công cụ như `nc -u` luôn thêm `\n`).
- Phiên **không tự hết hạn**: client biến mất mà không `BYE` vẫn giữ chỗ (UDP không báo cho server biết).

## Ví dụ (N = 2)

```
client A → HELLO         A ← WELCOME 1
client B → HELLO         B ← WELCOME 2
client C → HELLO         C ← FULL
A → SAY xin chao         A ← ECHO xin chao
B → COUNT                B ← COUNT 2
A → BYE                  A ← GOODBYE
C → HELLO                C ← WELCOME 1       (số nhỏ nhất còn trống)
A → SAY con khong        A ← ERR NOT_REGISTERED
```

## Ràng buộc và bộ chấm kiểm tra
- `N` từ 1 tới 50. Hai socket cùng IP nhưng **khác cổng** là hai client khác nhau: phải so sánh **cả IP lẫn cổng** khi tra bảng.
- Nội dung `SAY` dài tới 1400 byte, không chứa byte `0x00`. Mỗi lệnh phân biệt hoa thường và khớp **nguyên datagram** (`HELLOX`, `BYE now` là `ERR UNKNOWN`).
- Bộ chấm gửi dồn 30 datagram liền nhau từ một client và đòi đúng 30 phản hồi theo thứ tự; trộn ngẫu nhiên lệnh của tới 60 socket rồi so với mô hình.
- Server không được thoát hay chặn vì datagram rỗng hay client biến mất.

## Bẫy hay gặp
- Chỉ so **IP** (bỏ qua cổng): mọi socket của máy kiểm tra bị coi là một client.
- Trả lời về một địa chỉ cố định (địa chỉ của người đầu tiên) thay vì địa chỉ **của người vừa gửi**.
- Cấp số chỗ bằng bộ đếm tăng dần thay vì số nhỏ nhất đang trống; hoặc để `FULL` cũng tạo phiên.
- Quên đặt `buf[n] = 0` sau `recvfrom` rồi dùng `strcmp`: đọc phải phần rác còn lại của datagram dài hơn lần trước.

## Gợi ý
- Bảng phiên: mảng `Session { struct sockaddr_in addr; int used; int slot; }`. Tra bảng: duyệt các ô `used`, so `sin_addr.s_addr` và `sin_port`.
- Số chỗ nhỏ nhất còn trống: thử `s = 1..N`, với mỗi `s` duyệt bảng xem có phiên nào đang giữ `slot == s` không.
- Đặt `buf[n] = 0` sau `recvfrom` (cấp `BUF_SIZE - 1` byte) rồi mới dùng `strcmp`/`strncmp`.
