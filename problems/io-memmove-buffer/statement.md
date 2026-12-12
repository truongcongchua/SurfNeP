# Bộ đệm tích luỹ dòng bằng memchr và memmove

Server select giữ **một bộ đệm cho mỗi client**: mỗi lần `recv` được một mảnh dữ liệu, nối vào bộ đệm, rút ra mọi
**dòng hoàn chỉnh**, giữ lại phần dở cho lần sau. Bài này làm đúng việc đó, không có mạng.

```c
void *memcpy(void *dst, const void *src, size_t n);    // vùng KHÔNG được chồng lấn
void *memmove(void *dst, const void *src, size_t n);   // chồng lấn vẫn đúng
void *memchr(const void *s, int c, size_t n);          // tìm byte c trong n byte; NULL nếu không có
```

`strchr`, `strlen`, `strcpy` dừng ở `'\0'`; dữ liệu mạng **có thể chứa byte `0x00`**, nên với dữ liệu thô hãy dùng họ
`mem*` kèm độ dài tường minh.

## Đề bài

Viết hàm (không viết `main`):

```c
int feed(char *buf, int *leftover_len, int buf_cap,
         const char *data, int data_len,
         void (*on_line)(const char *line, int line_len));
```

- `on_line` là hàm **do bộ chấm truyền vào** (callback): bạn không viết nó, chỉ cần gọi nó **một lần cho mỗi dòng hoàn
  chỉnh**; bộ chấm sẽ tự in dòng đó ra. Không gọi `on_line` thì bộ chấm không nhận được dòng nào.
- `buf` là bộ đệm `buf_cap` byte, đang giữ `*leftover_len` byte còn dư từ lần gọi trước (dòng chưa kết thúc, nên chưa có `'\n'` nào; lần đầu `*leftover_len = 0`).
- `data` là `data_len` byte vừa nhận được (`1 <= data_len <= 256`), có thể chứa `0x00` và nhiều `'\n'`.
- Hàm nối `data` vào cuối `buf`, rồi với **mỗi `'\n'`** (theo thứ tự) gọi `on_line(line, line_len)`:
  - `line` trỏ tới đầu dòng, `line_len` là số byte của dòng **không tính `'\n'`** (có thể bằng 0);
  - `line[line_len]` phải bằng `'\0'` khi hàm gọi `on_line` (kết thúc dòng bằng `'\0'` thay cho `'\n'`);
  - `\r` đứng trước `'\n'` (nếu có) vẫn là một byte của dòng.
- Sau khi gọi xong, phần byte **sau `'\n'` cuối cùng** (dòng chưa đủ) phải được dời lên **đầu** `buf` và `*leftover_len` cập nhật
  đúng số byte đó, để lần gọi sau nối tiếp.
- Trả về **số dòng** đã gọi `on_line` trong lần này.

Bộ chấm gọi `feed` nhiều lần với các mảnh có độ dài khác nhau (1 byte, hàng chục byte, tối đa 256 byte) rồi in từng dòng
nhận được và nội dung còn lại trong `buf`.

## Ví dụ

Dữ liệu `hello\nworld\nxy` đưa vào từng mảnh 7 byte (`hello\nw`, `orld\nxy`):

```
5:hello
5:world
LEFT 2 [xy]
```

## Ràng buộc và bộ chấm kiểm tra
- `buf_cap = 512`. Mỗi dòng dài tối đa 255 byte (không tính `'\n'`), nên bộ đệm không bao giờ đầy.
- Dữ liệu chứa `0x00`, `\r`, mọi giá trị byte khác `'\n'`; dòng rỗng; nhiều dòng trong một mảnh; một dòng chia thành nhiều mảnh; mảnh
  kết thúc đúng tại `'\n'`; mảnh bắt đầu bằng `'\n'`.
- Tổng dữ liệu tới 600 KB.
- Bộ chấm kiểm tra `line[line_len] == '\0'`, giá trị trả về và nội dung phần dư.

## Kiến thức nền
Sao chép phần dư lên đầu bộ đệm là phép chép giữa hai vùng **chồng lấn** (nguồn nằm ngay sau đích): dùng `memmove`.
Dùng `memcpy` cho phép này là hành vi không xác định (bản gỡ lỗi ASan báo `memcpy-param-overlap`).
Đây chính là kỹ thuật bộ đệm riêng cho từng client trong `select-line-len` và `chat-select`.
