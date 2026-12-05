// Lời giải mẫu: fread(buf, 1, sizeof buf, in) trả số byte; fwrite đúng số byte vừa đọc; đóng cả hai tệp ở mọi nhánh.
#include <stdio.h>

long copy_file(const char *src, const char *dst) {
    FILE *in = fopen(src, "rb");
    if (!in) return -1;
    FILE *out = fopen(dst, "wb");
    if (!out) {
        fclose(in);
        return -1;
    }
    unsigned char buf[4096];
    long total = 0;
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, in)) > 0) {
        if (fwrite(buf, 1, n, out) != n) {
            fclose(in);
            fclose(out);
            return -1;
        }
        total += (long)n;
    }
    fclose(in);
    fclose(out);
    return total;
}
