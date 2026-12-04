# Chia mảng cho các luồng cộng

Đọc từ **stdin**: dòng đầu là hai số nguyên `n t`, tiếp theo là `n` số nguyên `a[0] … a[n-1]` (cách nhau bởi dấu cách
hoặc xuống dòng). Tạo **đúng `t` luồng** bằng `pthread_create`. Luồng thứ `i` (`0 ≤ i < t`) cộng các phần tử
`a[lo] … a[hi-1]` với

```
lo = i * n / t        hi = (i + 1) * n / t        (phép chia nguyên)
```

(các đoạn liền nhau, phủ kín mảng, chênh nhau tối đa 1 phần tử; nếu `n < t` thì có luồng nhận đoạn rỗng và tổng bằng 0).
Chờ mọi luồng xong rồi in ra stdout `t + 1` dòng:

```
part 0: <tổng đoạn 0>
part 1: <tổng đoạn 1>
...
part t-1: <tổng đoạn t-1>
total: <tổng toàn mảng>
```

Hàm `main` không được tự cộng các phần tử; `total` là tổng của `t` tổng riêng. Không có tham số dòng lệnh, không dùng `fork`.

## Bài này để làm gì
`thread-args` truyền cho luồng **một số** (chỉ số `i`) bằng ô `malloc`. Ở server thật, luồng cần nhiều thứ hơn (ví dụ `fd`,
địa chỉ client, bộ đếm riêng) và phải **trả kết quả về** cho luồng chính. Bài này luyện:

| Kỹ thuật | Làm ở bài này |
|---|---|
| Gói đối số của luồng vào một `struct` | `Task { lo, hi, sum }` |
| Mỗi luồng một `struct` **riêng**, truyền con trỏ tới nó | `&tasks[i]` là an toàn vì mỗi `i` là một phần tử khác nhau (khác với `&i`, dùng chung một biến) |
| Luồng ghi kết quả vào struct của chính nó, luồng chính đọc **sau** `pthread_join` | `tasks[i].sum` |
| Không dùng biến toàn cục chung để cộng dồn (cần mutex) | Mỗi luồng cộng vào `sum` riêng, tới `thread-visit-counter` mới cần khóa |

## Ràng buộc
- `0 ≤ n ≤ 100000`, `1 ≤ t ≤ 16`, mỗi `|a[i]| ≤ 10^9` (tổng tới `10^14`: dùng `long long`).
- Mảng `a[]` là biến toàn cục. Dùng `pthread_join` (không `detach`) để chờ.
- Phần chia đoạn dùng `(long long)i * n / t` để không tràn khi `n` lớn.

## Ví dụ

```
stdin :  7 3                stdout:  part 0: 3
         1 2 3 4 5 6 7               part 1: 7
                                     part 2: 18
                                     total: 28
```
(`t = 3`, `n = 7`: đoạn 0 = `a[0..1]` = 1+2, đoạn 1 = `a[2..3]` = 3+4, đoạn 2 = `a[4..6]` = 5+6+7.)

## Gợi ý
- `Task tasks[16]; pthread_t tid[16];` rồi `pthread_create(&tid[i], NULL, worker, &tasks[i]);`.
- Trong `worker`: `Task *t = arg;` rồi `for (i = t->lo; i < t->hi; i++) t->sum += a[i];` (nhớ gán `t->sum = 0` trước).
- Vòng `pthread_join` phải đứng **sau** vòng tạo luồng, đừng `join` ngay trong vòng tạo.
