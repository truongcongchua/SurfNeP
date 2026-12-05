// SAI có chủ đích: đúng kết quả nhưng không bao giờ fclose (dữ liệu chưa được đẩy ra tệp, rò FILE* và fd).
#include <ctype.h>
#include <stdio.h>

int copy_upper(const char *src, const char *dst) {
    FILE *in = fopen(src, "r");
    if (!in) return -1;
    FILE *out = fopen(dst, "w");
    if (!out) return -1;
    int c, lines = 0, last = '\n';
    while ((c = fgetc(in)) != EOF) {
        fputc(toupper(c), out);
        if (c == '\n') lines++;
        last = c;
    }
    if (last != '\n') lines++;
    return lines;
}
