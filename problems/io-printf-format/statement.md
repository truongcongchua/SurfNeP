# In bảng căn lề bằng printf và snprintf

Luyện **định dạng đầu ra**: độ rộng, căn lề, độ chính xác, và `snprintf` để dựng chuỗi trong bộ nhớ.

```c
int printf(const char *fmt, ...);
int snprintf(char *buf, size_t size, const char *fmt, ...);
```

| Định dạng | Nghĩa | Ví dụ |
|---|---|---|
| `%10s` | rộng 10, căn **phải** | `"       ab"` |
| `%-10s` | rộng 10, căn **trái** | `"ab        "` |
| `%.7s` | **tối đa** 7 ký tự của chuỗi | `"abcdefg"` từ `"abcdefghij"` |
| `%5d` | số nguyên, rộng 5, căn phải | `"   42"` |
| `%8.2f` | số thực, rộng 8, đúng 2 chữ số thập phân | `"   12.50"` |

`snprintf(buf, size, ...)` ghi tối đa `size - 1` ký tự cộng `'\0'` và trả về số ký tự **đáng lẽ** ghi.
Độ rộng chỉ là **tối thiểu**: giá trị dài hơn vẫn in đủ, không bị cắt.

## Đề bài

`stdin` gồm các dòng `<tên> <số lượng> <đơn giá>` (tên không có dấu cách, tối đa 40 ký tự; số lượng nguyên;
đơn giá thực). Dòng trống bỏ qua. In:

1. Dòng tiêu đề: `%-10s|%5s|%8s` với ba chuỗi `Name`, `Qty`, `Amount`.
2. Mỗi bản ghi một dòng: `%-10s|%5d|%8.2f` với tên hiển thị, số lượng và **thành tiền** = số lượng × đơn giá.
3. Dòng cuối: cùng định dạng, tên là `TOTAL`, số lượng là tổng số lượng, thành tiền là tổng các thành tiền
   (cộng theo thứ tự dòng).

**Tên hiển thị:** nếu tên dài hơn 10 ký tự thì lấy 7 ký tự đầu rồi thêm `...` (đúng 10 ký tự); ngược lại giữ nguyên.
Hãy dựng nó bằng `snprintf`.

## Ví dụ

Đầu vào:
```
apple 3 1.5
watermelon_big 2 12.345
x 10 0.005
```
Đầu ra:
```
Name      |  Qty|  Amount
apple     |    3|    4.50
waterme...|    2|   24.69
x         |   10|    0.05
TOTAL     |   15|   29.24
```

## Ràng buộc và bộ chấm kiểm tra
- Tên có thể chứa `%` (ví dụ `50%off`, `%s%s`): **không được** truyền dữ liệu của người dùng làm chuỗi định dạng.
- Số lượng trong khoảng −99999..99999, tổng số lượng vừa `int`; đơn giá có tối đa 3 chữ số thập phân, có thể âm.
- Có thể không có bản ghi nào (chỉ in tiêu đề và `TOTAL`). Thành tiền âm hoặc `-0.00` được in như `printf` in.
- Tên dài đúng 10 ký tự **không** bị cắt; dài 11 ký tự thì bị cắt.

## Kiến thức nền
`printf(name)` là lỗi nguy hiểm khi `name` chứa `%`; luôn viết `printf("%s", name)`.
