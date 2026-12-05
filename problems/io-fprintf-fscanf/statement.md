# Lưu và đọc danh sách điểm (fprintf, fscanf)

```c
int fprintf(FILE *fp, const char *fmt, ...);   // trả số ký tự đã ghi (âm nếu lỗi)
int fscanf(FILE *fp, const char *fmt, ...);    // trả SỐ TRƯỜNG đã gán; EOF (-1) khi hết dữ liệu trước trường đầu
int feof(FILE *fp);                            // chỉ đúng SAU KHI một lần đọc đã chạm cuối tệp
```

- `fscanf` giống `sscanf` nhưng đọc từ tệp; mọi khoảng trắng (cả xuống dòng) giữa các trường đều được bỏ qua.
- Chế độ `"w"` xoá nội dung cũ; `"a"` ghi nối vào cuối (tạo tệp nếu chưa có).
- **Đừng viết `while (!feof(fp))`**: `feof` chỉ đúng sau khi một lần đọc *thất bại* vì hết tệp, nên vòng lặp chạy thêm một lần
  với dữ liệu rác. Hãy dùng chính giá trị trả về của `fscanf` làm điều kiện lặp.

## Đề bài

Có sẵn tệp tiêu đề `scores.h` (khai báo cho bạn, bộ chấm dùng cùng một bản):

```c
#include "scores.h"
typedef struct { char name[32]; int age; double score; } Score;   // name không có dấu cách, tối đa 31 ký tự
```

Viết ba hàm (không viết `main`):

```c
int save_scores(const char *path, const Score *a, int n);
int append_score(const char *path, const Score *s);
int load_scores(const char *path, Score *a, int max);
```

**Khuôn dạng tệp:** mỗi bản ghi một dòng `tên tuổi điểm`, ngăn cách bởi **một dấu cách**, điểm in bằng `%.2f`, mỗi dòng kết thúc `'\n'`.

- `save_scores`: tạo/ghi đè `path` bằng `n` bản ghi (`n` có thể là 0: tệp rỗng). Trả `n`, hoặc `-1` nếu không mở được tệp.
- `append_score`: thêm **một** bản ghi vào cuối `path` (tệp chưa có thì tạo; bản ghi cũ giữ nguyên). Trả `0`, hoặc `-1` nếu không mở được.
- `load_scores`: đọc các bản ghi bằng `fscanf` vào `a[0..]`, **tối đa `max`** bản ghi. Dừng ở **bản ghi đầu tiên không đọc đủ 3 trường** (sai khuôn
  dạng) hoặc hết tệp. Trả số bản ghi đã nạp, hoặc `-1` nếu không mở được tệp. Dòng trống bị bỏ qua. `max` có thể bằng 0.

## Ví dụ

`save_scores("s.txt", {{"An",20,8.5},{"Binh",21,7.25}}, 2)` trả `2`, tệp chứa:
```
An 20 8.50
Binh 21 7.25
```
Với tệp `An 20 8.5\nBinh abc 7\nCuc 22 9\n`, `load_scores(..., max=10)` trả `1`: bản ghi thứ hai hỏng nên dừng.

## Ràng buộc và bộ chấm kiểm tra
- Tên chỉ gồm ký tự không phải khoảng trắng, tối đa 31 ký tự; tuổi nguyên; điểm thập phân (`%.2f` làm tròn như `printf`).
- Tệp nạp có thể có tới vài nghìn bản ghi, thiếu `'\n'` ở cuối, có dòng trống, hoặc có dòng hỏng (chữ ở chỗ số, thiếu trường) theo sau bởi dòng tên chữ.
- Mảng truyền vào `load_scores` chỉ có đúng `max` phần tử; ghi quá sẽ bị phát hiện.
- Bộ chấm gọi hàng trăm lần liên tiếp: quên `fclose` ở bất kỳ hàm nào sẽ bị bắt.

## Kiến thức nền
`fscanf(f, "%31s %d %lf", ...) == 3` đồng thời là điều kiện dừng khi hết tệp lẫn khi dữ liệu hỏng. Dùng `!= EOF` thì khi gặp dữ liệu hỏng, `fscanf` trả 1 hoặc 2
và vòng lặp không bao giờ kết thúc đúng.
