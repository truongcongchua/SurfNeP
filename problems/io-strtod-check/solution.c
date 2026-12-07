// Lời giải mẫu: giới hạn tập ký tự (chặn hex/inf/nan/khoảng trắng), strtod + kiểm tra end, rồi chặn tràn trên bằng DBL_MAX.
#include <errno.h>
#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char *end;
        errno = 0;
        double v = strtod(line, &end);
        if (line[strspn(line, "0123456789+-.eE")] != 0 || end == line || *end != 0 || v > DBL_MAX || v < -DBL_MAX)
            puts("BAD");
        else
            printf("NUM %.6g\n", v);
    }
    return 0;
}
