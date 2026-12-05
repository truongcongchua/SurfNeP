// Lời giải mẫu: mở src trước (lỗi thì không tạo dst), đóng cả hai tệp ở mọi nhánh; đếm dòng theo '\n', không theo số lần fgets.
#include <ctype.h>
#include <stdio.h>
#include <string.h>

int copy_upper(const char *src, const char *dst) {
    FILE *in = fopen(src, "r");
    if (!in) return -1;
    FILE *out = fopen(dst, "w");
    if (!out) {
        fclose(in);
        return -1;
    }
    char buf[256];
    int lines = 0;
    int last = '\n';
    while (fgets(buf, sizeof buf, in)) {
        size_t n = strlen(buf);
        for (size_t i = 0; i < n; i++) buf[i] = (char)toupper((unsigned char)buf[i]);
        fputs(buf, out);
        if (buf[n - 1] == '\n') lines++;
        last = buf[n - 1];
    }
    if (last != '\n') lines++;
    fclose(in);
    fclose(out);
    return lines;
}
