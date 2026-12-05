#include <stdio.h>

#include "rec.h"

// Không viết main(): bộ chấm có main riêng gọi các hàm này.
int rec_count(const char *path) {
    // TODO: fopen "rb"; fseek(f, 0, SEEK_END); ftell; chia cho sizeof(Rec); fclose
    (void)path;
    return -1;
}

int rec_get(const char *path, int idx, Rec *out) {
    // TODO: kiểm tra idx với rec_count; fseek(f, idx * sizeof(Rec), SEEK_SET); fread MỘT phần tử
    (void)path; (void)idx; (void)out;
    return -1;
}

int rec_put(const char *path, int idx, const Rec *r) {
    // TODO: fopen "r+b" (KHÔNG phải "wb"/"ab"); kiểm tra 0 <= idx <= count; fseek; fwrite
    (void)path; (void)idx; (void)r;
    return -1;
}
