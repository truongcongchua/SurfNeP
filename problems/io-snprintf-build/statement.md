# Dựng thông điệp vào bộ đệm cố định bằng snprintf

Server dựng phản hồi nhiều dòng vào một bộ đệm rồi `send` một lần. Bộ đệm có kích thước cố định, nên phải biết khi nào
**không vừa**.

```c
int snprintf(char *buf, size_t size, const char *fmt, ...);
```

- Ghi tối đa `size - 1` ký tự rồi `'\0'` (nếu `size > 0`).
- Trả về số ký tự **đáng lẽ** được ghi nếu bộ đệm đủ lớn (không tính `'\0'`). Giá trị `>= size` nghĩa là **bị cắt**.
- `size == 0` thì không ghi gì (khi đó `buf` có thể là `NULL`), nhưng vẫn trả về độ dài đáng lẽ ghi: đây là cách đo độ dài.

Cách dựng từng phần: `len += snprintf(buf + len, cap - len, ...)`. **Cẩn thận**: khi `len >= cap` thì `cap - len` là số
âm (kiểu `size_t` thành số cực lớn) và lần gọi sau sẽ ghi tràn ra ngoài `buf`. Phải chặn trước khi trừ.

## Đề bài

Mỗi dòng `stdin` là danh sách **từ** cách nhau bởi một hay nhiều dấu cách (có thể rỗng). Với mỗi dòng, dựng vào bộ đệm
`char buf[128]` thông điệp:

```
200 OK <k>\n
1. <từ 1>\n
2. <từ 2>\n
...
```

với `k` là số từ. Gọi `L` là độ dài thông điệp **không tính `'\0'`**. Rồi in:

- nếu `L <= 127` (vừa bộ đệm): in nguyên thông điệp;
- nếu `L >= 128`: in một dòng `413 TOO LARGE <L>`.

Dòng rỗng hoặc chỉ có dấu cách có `k = 0`, thông điệp là `200 OK 0\n`.

## Ví dụ

Đầu vào:
```
hello world

a
```
Đầu ra:
```
200 OK 2
1. hello
2. world
200 OK 0
200 OK 1
1. a
```
Một dòng gồm 5 từ dài 30 ký tự: thông điệp dài 5×34+9 = hơn 128, in `413 TOO LARGE <L>` với `L` là độ dài thật.

## Ràng buộc và bộ chấm kiểm tra
- Mỗi từ dài 1 đến 60 ký tự, tối đa 50 từ mỗi dòng; dòng có thể có `\r\n` và dòng cuối có thể không có `\n`.
- Có test cho `L` bằng 126, 127, 128, 129. Có test với 50 từ dài 60 ký tự (`L` khoảng 3000).
- Bộ đệm bắt buộc là 128 byte: không được tăng bộ đệm để "cho vừa". Chạy bản gỡ lỗi (ASan) sẽ bắt ghi tràn.

## Kiến thức nền
`sprintf` và `strcat` không có giới hạn kích thước, nên chúng là nguồn gốc của tràn bộ đệm. Luôn dùng `snprintf` và kiểm tra giá trị trả về.
