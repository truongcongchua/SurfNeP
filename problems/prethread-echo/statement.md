# Echo server tạo sẵn K luồng (prethreading)

Viết server chạy bằng `./server <cổng> <K>` (`1 ≤ K ≤ 32`) theo kỹ thuật **prethreading** trong lecture note §3.4:

1. Luồng chính tạo socket, `bind`, `listen(listener, 64)`, rồi tạo sẵn **đúng `K` luồng** (`pthread_create`) **trước khi có client nào đến**.
2. **Mỗi luồng tự lặp:** `accept()` trên **cùng một socket `listener`** → phục vụ client đó → `close(fd)` → quay lại `accept()`.
3. Luồng chính **không `accept`**: nó chỉ chờ (`pthread_join`) để tiến trình không thoát. Vậy tiến trình luôn có đúng `K + 1` luồng.
4. Server **không tạo luồng nào** khi có client đến, và không bao giờ tạo thêm.

Phục vụ một client là:

- gửi dòng chào `WELCOME <i>\n`, với `<i>` là **số thứ tự của luồng đang phục vụ** (`1 … K`, mỗi luồng một số riêng, cố định suốt đời luồng);
- rồi gửi trả **nguyên vẹn từng byte** nhận được (kể cả `0x00`) cho tới khi client đóng kết nối (`recv` trả `0` hoặc `-1`), sau đó `close(fd)`.

Hệ quả: tối đa `K` client được phục vụ **cùng lúc**. Client thứ `K + 1` vẫn kết nối được (nằm trong hàng đợi của `listen`),
nhưng **chưa nhận `WELCOME`** cho tới khi một luồng rảnh. Dữ liệu client gửi trong lúc chờ không mất: nó được echo sau `WELCOME`.

## Bài này để làm gì
`thread-echo` tạo luồng **mỗi khi có client** (theo `pthread_server.c`). Cách đó không giới hạn số luồng, và tạo luồng tốn thời gian ngay lúc client đang chờ.
Lecture note đưa thêm kỹ thuật **prethreading** (giống *preforking* của tiến trình): tạo luồng từ trước, mọi luồng chia nhau việc `accept`.
Đây cũng là cách hay gặp để **giới hạn số client đồng thời** (đề giữa kỳ dạng "tối đa N client"). Bài này luyện:

| Kỹ thuật | Làm ở bài này |
|---|---|
| Nhiều luồng cùng `accept()` trên một `listener` (nhân hệ điều hành chọn luồng nhận client; không cần mutex) | `worker()` |
| `listener` là biến **toàn cục** (mọi luồng cùng đọc) | `int listener;` |
| Mỗi luồng một số thứ tự riêng: `malloc` ô nhớ chứa `i + 1` cho từng luồng (không truyền `&i`) | `idx` trong `worker()` |
| Luồng không bao giờ kết thúc: vòng `while (1)`; luồng chính chờ bằng `pthread_join` thay cho vòng `accept` | `main()` |
| `close(fd)` ở **cuối mỗi lần phục vụ**: luồng sống mãi, nên quên `close` là rò rỉ fd dần dần | 300 client lần lượt |
| Giới hạn đồng thời nằm ở **số luồng**, không cần bộ đếm hay mutex | Test client thứ `K + 1` |

## Ràng buộc và bộ chấm kiểm tra
- `WELCOME <i>\n` là dòng đầu tiên mà client nhận được từ server; mọi byte sau đó là echo, đúng thứ tự.
- Ngay sau khi khởi động (chưa client nào), và trong suốt quá trình chạy (kể cả sau hàng trăm client), số luồng của tiến trình luôn là **`K + 1`**
  (bộ chấm đếm thư mục `/proc/<pid>/task`).
- Với `K` client đang kết nối cùng lúc, các số `<i>` nhận được là `K` số **khác nhau** thuộc `1 … K`.
- Client đóng kết nối thì luồng phục vụ nó phải quay lại `accept` ngay, kể cả khi client bị `RST` hoặc chỉ `shutdown` chiều gửi.
  Khi `shutdown` chiều gửi, server vẫn phải trả hết dữ liệu đã nhận rồi mới đóng.
- Tới 40 client chờ trong hàng đợi (`listen(listener, 64)`). Client đang chờ có thể đóng kết nối (đóng thường, không RST) trước khi được phục vụ: server không được thoát.
- Dữ liệu echo là luồng byte bất kỳ, có thể tới 1 MB, đến thành mảnh nhỏ hoặc một khối lớn.
- Chương trình chạy với giới hạn **256 file descriptor**; bộ chấm cho 300 client lần lượt vào-ra.
- Không in gì ra stdout.

## Ví dụ

```
./server 9000 2

A kết nối      → nhận WELCOME 1        (luồng 1 phục vụ A)
B kết nối      → nhận WELCOME 2        (luồng 2 phục vụ B)
C kết nối      → (chưa nhận gì: cả hai luồng đang bận)
A gửi "hi"     → nhận "hi"
A đóng         → luồng 1 quay lại accept → C nhận WELCOME 1
```

## Bẫy hay gặp
- **Truyền `&i` cho luồng:** `for (int i...) pthread_create(..., &i)`: các luồng đọc số `i` đã bị đổi. `malloc` một ô riêng (hoặc mảng `int idx[32]`, mỗi luồng một phần tử).
- **Luồng thoát sau client đầu tiên:** quên vòng `while (1)` quanh `accept`. Server phục vụ đúng `K` client rồi "chết dần".
- **Luồng chính `accept` rồi giao `fd` cho luồng:** đó là mô hình khác (cần hàng đợi + mutex), không làm ở bài này. Ở đây **luồng con** tự `accept`.
- **Luồng chính `return` sớm:** `main` kết thúc thì cả tiến trình (mọi luồng) chết. Cần `pthread_join` (hoặc `while (1) pause();`).
- **Quên `close(fd)`:** luồng sống mãi nên fd không bao giờ được trả; sau 256 client `accept` báo `EMFILE`.
- **Dùng `strlen` để gửi trả:** dữ liệu có `0x00`; hãy gửi đúng số byte `recv` trả về.

## Gợi ý
- Mẫu luồng và `listener` toàn cục: xem `pthread_server.c` (luồng) và `preforking_server.c` (ý tưởng "tạo sẵn, cùng `accept`").
- Gợi ý khung: `main`: `socket/bind/listen` → vòng tạo `K` luồng → vòng `pthread_join`. `worker`: `while (1) { fd = accept(listener, NULL, NULL); ...; close(fd); }`.
- Dòng chào có độ dài thay đổi: `sprintf(hello, "WELCOME %d\n", idx); send(fd, hello, strlen(hello), 0);`.
