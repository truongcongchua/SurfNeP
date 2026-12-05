// Lời giải mẫu: fwrite/fread với size = sizeof(Rec), nmemb = số bản ghi; giá trị trả về là số PHẦN TỬ.
#include <stdio.h>

#include "rec.h"

int save_bin(const char *path, const Rec *a, int n) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    size_t k = fwrite(a, sizeof(Rec), (size_t)n, f);
    fclose(f);
    return k == (size_t)n ? n : -1;
}

int load_bin(const char *path, Rec *a, int max) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    size_t k = fread(a, sizeof(Rec), (size_t)max, f);
    fclose(f);
    return (int)k;
}
