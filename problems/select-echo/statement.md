# Echo server dùng select

Viết server chạy bằng `./server <cổng>`. Server gửi trả **nguyên vẹn từng byte** nhận được từ
client (kể cả byte `0x00` và dữ liệu nhị phân), cho đến khi client đóng kết nối (`recv` trả `0`).
Server **không được thoát** khi một client ngắt kết nối.

Server phải phục vụ **đồng thời** nhiều client (tối thiểu 50) trong **một tiến trình, một luồng**,
bằng **`select()`**: mỗi vòng lặp dựng `fd_set` gồm socket lắng nghe và mọi socket client, gọi `select`,
rồi `accept` hoặc `recv`/`send` trên những socket sẵn sàng.

**Không được dùng:** `fork`, `pthread`, `poll`, `epoll`. Bộ chấm kiểm tra điều này (verdict `CV`).

## Ví dụ

```
client gửi: "xin chao\n"    →  server gửi lại: "xin chao\n"
client gửi 3 byte 00 FF 41  →  server gửi lại: 00 FF 41
```

Hai client cùng kết nối: client A im lặng thì client B vẫn được echo ngay (không chờ A).

## Bài khởi động
Nếu chưa quen `select`, làm hai bài này trước. Mỗi bài luyện một nửa của bài này và dễ hơn nó:

| Bài | Luyện | Dùng lại ở bài này |
|---|---|---|
| `select-two-ports` | Dựng `fd_set` mỗi vòng, `max_fd + 1`, `FD_ISSET` cho từng socket nghe, `accept` không chặn, một luồng phục vụ hai nguồn | Khung vòng lặp `select` |
| `select-online-count` | Mảng `client_list[]`: thêm khi `accept`, `close` **và** xoá khi `recv <= 0`, đọc dữ liệu client | Quản lý danh sách client. Phần còn lại ở bài này là `send` trả đúng dữ liệu (luồng byte lớn, bộ đệm đầy) |

## Ràng buộc và bộ chấm kiểm tra
- Dữ liệu là **luồng byte** bất kỳ (kể cả `0x00`), đến thành mảnh ngẫu nhiên hoặc dính thành khối lớn (tới 1 MB).
- Client có thể ngừng gửi (`shutdown`) rồi chờ đọc: server phải gửi trả **hết** rồi mới đóng.
- Client có thể gửi tới khi đầy bộ đệm rồi mới đọc: server phải gửi đủ, không được bỏ client.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 client lần lượt vào-ra
  (quên `close()` là hết fd).
- Tới 50 client cùng lúc, gửi xen kẽ theo thứ tự ngẫu nhiên; client im lặng không được làm treo client khác.

## Kiến thức nền
Lecture notes §3.5: `fd_set` bị `select` **ghi đè**, nên phải dựng lại mỗi vòng lặp; tham số đầu
là `maxfd + 1`; khi `recv` trả về 0 thì `close` và bỏ fd khỏi danh sách.
