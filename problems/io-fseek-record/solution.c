// Lời giải mẫu: kích thước bằng fseek(END)+ftell; vị trí bản ghi = idx * sizeof(Rec); sửa tại chỗ bằng "r+b".
#include <stdio.h>

#include "rec.h"

static long file_size(FILE *f) {
    fseek(f, 0, SEEK_END);
    return ftell(f);
}

int rec_count(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    long size = file_size(f);
    fclose(f);
    return (int)(size / (long)sizeof(Rec));
}

int rec_get(const char *path, int idx, Rec *out) {
    if (idx < 0) return -1;
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    if ((long)idx >= file_size(f) / (long)sizeof(Rec)) {
        fclose(f);
        return -1;
    }
    fseek(f, (long)idx * (long)sizeof(Rec), SEEK_SET);
    size_t k = fread(out, sizeof(Rec), 1, f);
    fclose(f);
    return k == 1 ? 0 : -1;
}

int rec_put(const char *path, int idx, const Rec *r) {
    if (idx < 0) return -1;
    FILE *f = fopen(path, "r+b");
    if (!f) return -1;
    if ((long)idx > file_size(f) / (long)sizeof(Rec)) {
        fclose(f);
        return -1;
    }
    fseek(f, (long)idx * (long)sizeof(Rec), SEEK_SET);
    size_t k = fwrite(r, sizeof(Rec), 1, f);
    fclose(f);
    return k == 1 ? 0 : -1;
}
