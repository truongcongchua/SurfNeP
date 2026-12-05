#include <stdio.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
long copy_file(const char *src, const char *dst) {
    // TODO: fopen(src, "rb"), fopen(dst, "wb") (đóng src nếu dst lỗi)
    // TODO: vòng lặp fread(buf, 1, sizeof buf, in) rồi fwrite đúng số byte vừa đọc; cộng dồn tổng
    (void)src; (void)dst;
    return -1;
}
