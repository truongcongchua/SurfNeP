# Đếm độ dài từng dòng, mỗi client một bộ đệm

Viết server `./server <cổng>` **một tiến trình, một luồng**, dùng **`select()`** phục vụ nhiều client cùng lúc.
Mỗi client gửi các **dòng** kết thúc bằng `\n`. Với **mỗi dòng hoàn chỉnh** nhận được, server trả lại đúng một dòng:

```
LEN <n>\n
```

trong đó `n` là số byte của dòng **không tính** `\n` kết thúc và **không tính một `\r`** đứng ngay trước `\n` (nếu có).
Dòng trống (`\n` hoặc `\r\n`) cho `LEN 0`.

- Server **không chào** khi client kết nối; chỉ trả lời khi đủ một dòng.
- Các câu trả lời đi **đúng thứ tự** các dòng của client đó.
- Client đóng kết nối (kể cả `shutdown` chiều gửi, hay bị reset) thì `close` socket của nó. Một dòng **dở dang**
  (chưa có `\n`) tới lúc đó bị bỏ, **không** trả lời.
- Mỗi dòng dài tối đa 1000 byte. Tới 50 client cùng lúc.

**Không được dùng:** `fork`, `pthread`, `poll`, `epoll`. Bộ chấm kiểm tra điều này (verdict `CV`).

## Bài này để làm gì

TCP là **dòng byte**, không có ranh giới gói tin: một lệnh có thể đến thành nhiều mảnh, và nhiều lệnh có thể
dính nhau trong một lần `recv`. Bài này luyện **một kỹ thuật duy nhất**: ghép dòng cho từng client, với
đúng cấu trúc `Client { fd, buf, len }` mà `fly-auth`, `chat-select`, `telnet-select` dùng.

| Tình huống | Việc phải làm |
|---|---|
| `recv` trả về nửa dòng (`"LEN"` rồi `"GTH\n"`) | giữ lại trong `buf` của **chính client đó**, chưa trả lời |
| `recv` trả về nhiều dòng dính nhau | lặp `memchr(buf, '\n', len)` và trả lời **từng** dòng |
| `recv` trả về `2 dòng + nửa dòng` | trả lời 2 dòng, `memmove` nửa dòng lên đầu `buf` |
| Hai client cùng gửi dở dang xen kẽ | mỗi client một `buf`/`len` riêng, không dùng biến chung |
| `\r\n` | bỏ **một** `\r` cuối dòng khi tính `n` |

Khác `tcp-recv-line` (một socket, hàm trả từng dòng): ở đây mọi client chia sẻ một vòng `select`, nên bộ đệm
phải nằm **trong từng client**, và mỗi lần `recv` có thể ra nhiều dòng cùng lúc.

## Ví dụ

```
A gửi "hello\n"          → A nhận "LEN 5\n"
A gửi "ab"               → (chưa có gì)
B gửi "xyz\r\n"          → B nhận "LEN 3\n"
A gửi "c\nd\n"           → A nhận "LEN 3\n" rồi "LEN 1\n"     (dòng "abc" và "d")
A gửi "\n"               → A nhận "LEN 0\n"
```

## Ràng buộc và bộ chấm kiểm tra
- Dữ liệu có thể đến **từng byte một**, hoặc hàng chục dòng dính nhau trong một lần gửi, kể cả dòng cuối đang dở.
- Hai client xen kẽ các mảnh dở dang của dòng của mình.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 client lần lượt vào-ra.

## Gợi ý
- Dựng `fd_set` mỗi vòng từ mảng client như `select-online-count`.
- `recv(c->fd, c->buf + c->len, BUF_SIZE - c->len, 0)`: nối vào **sau** phần dở dang, không phải ghi đè từ đầu.
- Sau khi cắt hết dòng, `c->len -= start; memmove(c->buf, c->buf + start, c->len);` rồi mới `recv` tiếp.
