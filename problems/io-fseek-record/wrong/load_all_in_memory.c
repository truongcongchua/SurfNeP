// SAI có chủ đích: nạp cả tệp vào mảng tĩnh 1000 bản ghi rồi ghi lại toàn bộ; sai với tệp lớn hơn 1000 bản ghi.
#include <stdio.h>

#include "rec.h"

static Rec all[1000];

static int load(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    int n = (int)fread(all, sizeof(Rec), 1000, f);
    fclose(f);
    return n;
}

int rec_count(const char *path) { return load(path); }

int rec_get(const char *path, int idx, Rec *out) {
    int n = load(path);
    if (n < 0 || idx < 0 || idx >= n) return -1;
    *out = all[idx];
    return 0;
}

int rec_put(const char *path, int idx, const Rec *r) {
    int n = load(path);
    if (n < 0 || idx < 0 || idx > n) return -1;
    all[idx] = *r;
    if (idx == n) n++;
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    fwrite(all, sizeof(Rec), (size_t)n, f);
    fclose(f);
    return 0;
}
