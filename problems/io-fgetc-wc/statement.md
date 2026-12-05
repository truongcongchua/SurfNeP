# Tự viết wc bằng fgetc

Luyện **một** hàm: `fgetc` và cách nhận biết hết dữ liệu.

```c
int fgetc(FILE *fp);
```

- Trả về byte vừa đọc **dưới dạng số `0..255`** (kiểu `int`), hoặc `EOF` (giá trị `-1`) khi hết dữ liệu hoặc lỗi.
- Vì trả về `int` nên `EOF` không bao giờ trùng với một byte hợp lệ. Gán kết quả vào biến kiểu `char`
  thì mất đặc tính đó.

## Đề bài

Đọc toàn bộ `stdin` **từng byte một bằng `fgetc`** và in một dòng:

```
<số byte> <số dòng> <số từ>
```

- **Số byte**: tổng số byte đọc được.
- **Số dòng**: số byte `'\n'` (giống `wc -l`; dòng cuối không có `'\n'` thì không được tính).
- **Số từ**: số đoạn liên tiếp gồm các byte **không phải** khoảng trắng. Khoảng trắng chỉ gồm 4 byte:
  dấu cách `' '`, tab `'\t'`, `'\n'` và `'\r'`. Mọi byte khác (kể cả `0x00` và `0xFF`) thuộc về một từ.

## Ví dụ

Đầu vào (`·` là dấu cách):
```
hello·world
··xin·chao
```
Đầu ra: `23 2 4`

## Ràng buộc và bộ chấm kiểm tra
- Đầu vào là **dữ liệu nhị phân bất kỳ**: có thể rỗng, chứa byte `0x00`, `0xFF`, đủ 256 giá trị byte.
- Tối đa vài MB. Không được đọc cả đầu vào vào mảng cố định (bộ nhớ không đủ cho test lớn).
- Chỉ in đúng một dòng.

## Kiến thức nền
Tại sao `while ((c = fgetc(stdin)) != EOF)` với `char c` sai? Byte `0xFF` được gán vào `char` có dấu thành `-1`,
đúng bằng `EOF`, nên vòng lặp dừng sớm giữa dữ liệu.
