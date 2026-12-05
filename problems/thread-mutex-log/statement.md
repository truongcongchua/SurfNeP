# Nhiều luồng cùng ghi nhật ký chung

Đọc từ **stdin** một dòng hai số nguyên `t k`. Tạo **đúng `t` luồng** bằng `pthread_create`. Luồng thứ `i` (`0 ≤ i < t`) ghi
`k` lần số `i` vào **một nhật ký chung** (mảng toàn cục), mỗi lần là hai bước:

```c
logbuf[n] = i;      // ghi vào ô trống kế tiếp
sched_yield();      // nhường CPU cho luồng khác (giả làm việc chậm giữa hai bước)
n++;                // rồi dịch con trỏ ghi
```

Chờ mọi luồng xong rồi in ra stdout `t + 1` dòng:

```
thread 0: <số ô của logbuf[0..n-1] có giá trị 0>
thread 1: <số ô có giá trị 1>
...
thread t-1: <số ô có giá trị t-1>
total: <n>
```

Chạy đúng thì mỗi luồng có `k` ô và `total` là `t * k`. Không có tham số dòng lệnh, không dùng `fork`.

## Bài này để làm gì
Đây là bước khởi động cho `thread-visit-counter` và `thread-stock`. Ở hai bài đó, nhiều luồng (mỗi luồng một client) cùng sửa
**một biến dùng chung**, và lỗi nằm ở chỗ **hai bước đọc-rồi-ghi bị chen ngang**. Bài này luyện đúng phần đó, chưa có mạng, chưa có tệp:

| Kỹ thuật dùng ở bài sau | Làm ở bài này |
|---|---|
| Biến dùng chung của mọi luồng là biến **toàn cục** | `logbuf[]`, `n` |
| Vùng găng (critical section): mọi bước phụ thuộc nhau phải nằm **trong một lần khóa** | `logbuf[n] = id; sched_yield(); n++;` |
| `pthread_mutex_t` là biến **toàn cục** dùng chung, khởi tạo bằng `PTHREAD_MUTEX_INITIALIZER` | `lock` |
| Mỗi `lock` có đúng một `unlock` đi kèm | Vòng `for` ghi `k` lần |
| Không bao giờ khóa bằng một mutex riêng của từng luồng (mỗi luồng một ổ khóa thì không ai chặn ai) | Test bắt lỗi mutex khai báo trong hàm luồng |

(Ví dụ gốc trong lecture note là `counter++` hai luồng và chèn `printf` vào giữa để lỗi dễ hiện. Ở đây dùng mảng + chỉ số và
`sched_yield()` (hàm thầy dùng trong `pthread_server`-bản-lecture) với cùng mục đích: lỗi hiện ra chắc chắn, kể cả khi trình biên dịch tối ưu hóa.)

## Ràng buộc
- `1 ≤ t ≤ 16`, `0 ≤ k ≤ 5000`, và `t * k ≤ 80000`. Mảng `logbuf[]` có 80000 phần tử, đặt giá trị ban đầu `-1` cho mọi ô.
- Luồng `i` phải nhận số `i` của **chính nó** (mỗi luồng một ô nhớ riêng, như `thread-args`; đừng truyền `&i`).
- Dùng `pthread_join` (không `detach`) để chờ. Hàm `main` không được tự ghi vào `logbuf`.
- Nếu input rỗng thì không in gì.

## Ví dụ

```
stdin :  3 4                stdout:  thread 0: 4
                                     thread 1: 4
                                     thread 2: 4
                                     total: 12
```

## Gợi ý
- Khóa **cả hai bước** cùng một lần: `lock(); logbuf[n] = id; sched_yield(); n++; unlock();`. Chỉ khóa riêng `n++` thì hai luồng vẫn có thể cùng
  ghi vào ô `n` (một giá trị bị mất, để lại một ô trống `-1`).
- `pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;` đặt **ngoài** mọi hàm. Khai báo trong `worker` là mỗi luồng một ổ khóa riêng: vô dụng.
- Đừng giữ khóa lâu hơn cần thiết (ví dụ khóa cả vòng `for` thì đúng nhưng các luồng chạy lần lượt, mất ý nghĩa của đa luồng). Ở bài này chấp nhận
  được; ở server thật, **đừng khóa khi đang `send`/`recv`**.
- Nếu kết quả đúng lúc này mà sai lúc khác, gần như chắc chắn là thiếu khóa: lỗi chạy đua không xảy ra ở mọi lần chạy.
