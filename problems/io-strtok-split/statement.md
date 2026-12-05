# Tách bản ghi và trường bằng strtok

```c
char *strtok(char *str, const char *delim);
char *strtok_r(char *str, const char *delim, char **saveptr);
```

- Lần gọi đầu truyền `str`; các lần sau truyền `NULL`. Trả về `NULL` khi hết.
- `delim` là **tập** các ký tự phân cách (không phải một chuỗi): mọi ký tự trong `delim` đều là dấu phân cách.
- Nhiều dấu phân cách liền nhau được **gộp**, đầu và cuối chuỗi cũng bị bỏ: `"a,,b"` chỉ cho ra `a` và `b`.
- **Sửa chuỗi gốc**: mỗi dấu phân cách bị thay bằng `'\0'`.
- `strtok` nhớ trạng thái trong **một biến tĩnh duy nhất**. `strtok_r` lưu trạng thái trong `saveptr` do bạn cấp, nên dùng được
  lồng nhau.

## Đề bài

Mỗi dòng `stdin` có dạng `bản_ghi;bản_ghi;...`, mỗi bản ghi là `trường,trường,...`. Với dòng số `L` (đếm từ 1) in:

- với mỗi **bản ghi** (đoạn liên tiếp khác `;`, bản ghi thứ `R` đếm từ 1):
  `L<L> R<R>: <số trường> [<trường 1>] [<trường 2>] ...`
  (trường là đoạn liên tiếp khác `,`; trường rỗng bị bỏ; bản ghi chỉ gồm toàn dấu `,` có `0` trường);
- nếu dòng không có bản ghi nào: `L<L> none`;
- cuối cùng luôn in `L<L> src=<dòng gốc, đã bỏ \r\n>`, dòng gốc phải **nguyên vẹn**.

Trường có thể chứa dấu cách và mọi ký tự khác `,` `;`; giữ nguyên.

## Ví dụ

Đầu vào:
```
a,b,c;d,,e;;f
;;
x y,,z
```
Đầu ra:
```
L1 R1: 3 [a] [b] [c]
L1 R2: 2 [d] [e]
L1 R3: 1 [f]
L1 src=a,b,c;d,,e;;f
L2 none
L2 src=;;
L3 R1: 2 [x y] [z]
L3 src=x y,,z
```

## Ràng buộc và bộ chấm kiểm tra
- Dòng dài tối đa 1000 ký tự; mỗi bản ghi tối đa 100 trường; có thể có `\r\n`, dòng rỗng, dòng cuối không có `\n`.
- Dùng `strtok` lồng nhau sẽ sai: hàm trong sẽ ghi đè trạng thái của vòng ngoài. Hãy dùng `strtok_r`, hoặc tách xong
  vòng ngoài vào mảng rồi mới tách vòng trong.
- In lại dòng gốc sau khi tách: phải sao chép dòng ra bản làm việc trước khi gọi `strtok`.

## Kiến thức nền
`a,,b` là 2 trường chứ không phải 3: `strtok` không phân biệt "trường rỗng" với "hai dấu phân cách liền nhau". Nếu cần
giữ trường rỗng phải dùng `strchr` hoặc `strsep`, không phải `strtok`.
