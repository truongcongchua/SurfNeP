# Bộ đếm lượt truy cập đa luồng

Viết server `./server <cổng>` làm đúng một việc với mỗi kết nối: **tăng một bộ đếm lưu trong tệp `counter.txt`**
(ở thư mục hiện hành), gửi `VISIT <n>\n` với `n` là giá trị mới, rồi đóng kết nối. Server **không đọc** gì từ client.

Mỗi client được phục vụ trong **một luồng riêng** (`pthread_create` + `pthread_detach`). **Không được dùng:** `fork`, `select`, `poll`, `epoll`.

## Bài này để làm gì
Đây là bài đầu tiên có **dữ liệu dùng chung giữa các luồng**. Việc "đọc số trong tệp → cộng 1 → ghi lại" gồm nhiều bước,
nếu hai luồng chen nhau thì cả hai cùng đọc `41` và cùng ghi `42`: hai client nhận cùng một số và mất một lượt.

| Kỹ thuật | Làm ở bài này |
|---|---|
| `pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;` là biến **toàn cục** (mọi luồng cùng khóa một ổ) | Biến cục bộ trong hàm thì mỗi luồng có một ổ khóa riêng, vô tác dụng |
| `pthread_mutex_lock` … `pthread_mutex_unlock` bao quanh **cả** đọc, cộng, ghi | Mở khóa sau khi đọc (trước khi ghi) vẫn mất lượt |
| Luồng tự `close(fd)` và `fclose` tệp | 300 lượt trong giới hạn 256 file descriptor |
| `malloc` ô `int` chứa `fd` cho từng luồng | Như `thread-args` |

## Giao thức
- Kết nối mới → server tăng bộ đếm → gửi đúng `VISIT <n>\n` (n viết thập phân, không thừa số 0 đứng đầu) → đóng.
- `counter.txt` chứa số lượt hiện tại dưới dạng chữ số thập phân, tệp **chỉ có một số** (ghi đè, không nối thêm). Có thể có `\n` ở cuối.
- Tệp chưa tồn tại, rỗng, hoặc không bắt đầu bằng một số → coi giá trị hiện tại là 0 (kết nối đầu tiên nhận `VISIT 1`).
  Tệp có sẵn `100` → kết nối kế tiếp nhận `VISIT 101`. Server **đọc lại tệp ở mỗi kết nối** (không cache trong biến).
- Số lượt có thể vượt `2^31`: dùng `long` hoặc `long long`.
- Mỗi kết nối được tính một lượt, kể cả khi client đóng ngay mà không đọc lời chào.

## Ràng buộc và bộ chấm kiểm tra
- Tới 50 client cùng lúc: các số trả về phải là **mỗi số đúng một lần** (không trùng, không bỏ sót), và sau khi xong, `counter.txt` chứa số lớn nhất.
- Chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 lượt (6 đợt x 50 client).
- Chiều gửi của client có thể bị `shutdown`; client có thể RST: server không được thoát.
- Không in gì ra stdout.

## Ví dụ

```
counter.txt chưa có
client A kết nối   ← VISIT 1        (counter.txt = 1)
client B kết nối   ← VISIT 2        (counter.txt = 2)
50 client cùng lúc ← VISIT 3 … VISIT 52, mỗi số đúng một lần
```

## Gợi ý
- Đặt cả "đọc – cộng – ghi" vào một hàm `next_visit()` và khóa mutex ở đầu, mở ở cuối hàm đó.
- Đọc bằng `fopen("counter.txt", "r")` + `fscanf("%ld")` (kiểm tra kết quả `fscanf`!), ghi bằng `fopen("counter.txt", "w")`
  (mở bằng `"w"` là ghi đè). Nhớ `fclose` cả hai lần.
- Gửi lời chào **sau khi** mở khóa; đừng giữ khóa khi gọi `send` (client chậm sẽ giữ cả server).
