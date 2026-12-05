// SAI có chủ đích: copy bằng fgets/fputs/strlen nên dừng ở byte 0x00 và đếm sai với dữ liệu nhị phân.
#include <stdio.h>
#include <string.h>

long copy_file(const char *src, const char *dst) {
    FILE *in = fopen(src, "rb");
    if (!in) return -1;
    FILE *out = fopen(dst, "wb");
    if (!out) {
        fclose(in);
        return -1;
    }
    char buf[1024];
    long total = 0;
    while (fgets(buf, sizeof buf, in)) {
        fputs(buf, out);
        total += (long)strlen(buf);
    }
    fclose(in);
    fclose(out);
    return total;
}
