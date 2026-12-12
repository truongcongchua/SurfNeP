#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[8192];
    if (!fgets(line, sizeof line, stdin)) return 0;
    long hold_seconds = atol(line);  // dòng đầu: T
    // TODO: mảng các lượt giữ (chủ, chuyến, danh sách ghế, trạng thái, hạn)
    while (fgets(line, sizeof line, stdin)) {
        // TODO: bỏ '\n' rồi bỏ đúng một '\r' cuối dòng; tách thành các thành phần (strtok_r)
        // TODO: đọc t = số đầu tiên rồi NHẢ các lượt giữ hết hạn (hạn <= t) NGAY, trước mọi kiểm tra
        // TODO: kiểm tra user, rồi SEATS / HOLD / PAY / RELEASE / MYHOLDS theo thứ tự lỗi trong đề
    }
    (void)hold_seconds;
    return 0;
}
