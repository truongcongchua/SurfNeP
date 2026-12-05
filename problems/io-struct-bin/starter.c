#include <stdio.h>

#include "rec.h"

// Không viết main(): bộ chấm có main riêng gọi các hàm này.
int save_bin(const char *path, const Rec *a, int n) {
    // TODO: fopen "wb"; MỘT lần fwrite(a, sizeof(Rec), n, f); so giá trị trả về với n; fclose
    (void)path; (void)a; (void)n;
    return -1;
}

int load_bin(const char *path, Rec *a, int max) {
    // TODO: fopen "rb"; MỘT lần fread(a, sizeof(Rec), max, f) trả số bản ghi; fclose
    (void)path; (void)a; (void)max;
    return -1;
}
