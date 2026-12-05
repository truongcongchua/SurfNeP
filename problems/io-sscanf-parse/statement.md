# Kiểm tra bản ghi bằng sscanf

Luyện **giá trị trả về của `sscanf`**, hàm dùng nhiều nhất để tách lệnh giao thức.

```c
int sscanf(const char *str, const char *fmt, ...);
```

- Trả về **số trường đã gán thành công** (không tính `%n`, không tính trường bị `%*d` bỏ qua).
- Trả về `EOF` (−1) nếu hết chuỗi **trước khi** đọc được trường đầu tiên (ví dụ chuỗi rỗng hoặc toàn khoảng trắng).
- Dừng ở trường đầu tiên không khớp; các trường sau không được gán.
- `%s` bỏ qua khoảng trắng đầu, đọc tới khoảng trắng kế tiếp. **Luôn ghi độ rộng**: `%19s` đọc tối đa 19 ký tự
  (cộng `'\0'` là 20 byte) và chống tràn bộ đệm.

## Đề bài

Mỗi dòng `stdin` là một bản ghi sinh viên dự kiến có dạng:

```
<mssv> <tên> <điểm>
```

Với **mỗi dòng** (kể cả dòng rỗng) in đúng một dòng kết quả:

- `OK <tên> <điểm>` với `điểm` in bằng `%.2f`, nếu dòng hợp lệ;
- `ERR` nếu không hợp lệ.

Dòng **hợp lệ** khi và chỉ khi:

1. Có **đúng 3 trường** cách nhau bởi một hay nhiều dấu cách (đầu dòng và cuối dòng có thể có dấu cách thừa).
2. `mssv` là số nguyên từ `1` đến `99999999`.
3. `tên` gồm 1 đến **19** ký tự khác khoảng trắng (có thể chứa ký tự như `%`, `.`, chữ số...).
4. `điểm` là số thực thập phân (dạng `8`, `7.5`, `10.00`) có giá trị từ `0` đến `10` (cả hai đầu).

Dòng có thể kết thúc bằng `\r\n`; ký tự `\r` đó không thuộc về trường nào.

## Ví dụ

Đầu vào:
```
20201234 Nam 8.5
20201235 Lan
20201236 Hoa 7 thua
  5   Bao   10
-3 Minh 5
0 X 1
99999999 Z 0.126
```
Đầu ra:
```
OK Nam 8.50
ERR
ERR
OK Bao 10.00
ERR
ERR
OK Z 0.13
```

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài tối đa 200 ký tự; có thể có dòng rỗng (→ `ERR`), dòng cuối không có `\n`.
- Không có điểm dạng mũ (`1e1`), thập lục phân, `nan`, `inf`. `mssv` luôn tối đa 9 chữ số.
- Tên dài 20 ký tự trở lên phải là `ERR`; bộ chấm chạy cả bản gỡ lỗi với ASan nên tràn bộ đệm sẽ bị bắt.

## Kiến thức nền
Một lần `sscanf` trả về `2` khi dòng thiếu trường, trả về `3` khi **có thể đủ** nhưng chưa chắc hết dòng
(`"1 Nam 7 thua"` vẫn trả `3`). Để biết còn dư gì không, thêm một trường thử `%1s` vào cuối và đòi giá trị trả về
đúng bằng 3.
