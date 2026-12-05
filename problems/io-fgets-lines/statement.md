# Đánh số dòng bằng fgets

Bài đầu tiên trong nhóm luyện hàm đọc ghi. Chỉ luyện **một** hàm: `fgets`.

```c
char *fgets(char *buf, int size, FILE *fp);
```

- Đọc **tối đa `size - 1`** byte, dừng sau khi đọc `'\n'`, luôn thêm `'\0'` ở cuối.
- **Giữ lại** `'\n'` trong `buf` nếu gặp nó.
- Trả về `buf`; trả về `NULL` khi hết dữ liệu (không đọc được byte nào) hoặc lỗi.

## Đề bài

Đọc `stdin` từng dòng. Với dòng thứ `i` (đếm từ 1) in một dòng:

```
<i> <độ dài>: <nội dung>
```

`độ dài` là số ký tự của dòng **không tính `'\n'`**, `nội dung` là dòng đó đã bỏ `'\n'`.

## Ví dụ

Đầu vào:
```
hello
  hai  dau cach

cuoi
```
Đầu ra:
```
1 5: hello
2 15:   hai  dau cach
3 0: 
4 4: cuoi
```
(Dòng 3 là dòng rỗng: độ dài 0, sau dấu hai chấm không có gì.)

## Ràng buộc và bộ chấm kiểm tra
- Mỗi dòng dài **tối đa 1000 ký tự** (không tính `'\n'`). Nội dung chỉ gồm ký tự in được, dấu cách và tab.
- Dòng cuối có thể **không có `'\n'`**; vẫn là một dòng.
- Đầu vào có thể rỗng (không in gì), có dòng rỗng, có nhiều nghìn dòng.
- Không được dùng `gets`.

## Kiến thức nền
Bộ đệm phải chứa được dòng dài nhất **cùng `'\n'` và `'\0'`**; nếu `buf` quá nhỏ, `fgets` trả
về nửa dòng và dòng đó bị tính thành hai. Bỏ `'\n'`: `buf[strcspn(buf, "\n")] = 0;`.
