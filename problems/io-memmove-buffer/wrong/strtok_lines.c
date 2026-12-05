// SAI có chủ đích: dùng strchr/strlen (dừng ở byte 0x00) và không giữ phần dư chuẩn.
#include <string.h>

int feed(char *buf, int *len, int cap, const char *data, int n, void (*on_line)(const char *line, int len)) {
    (void)cap;
    memcpy(buf + *len, data, (size_t)n);
    *len += n;
    buf[*len] = 0;
    int lines = 0;
    char *p = buf;
    char *nl;
    while ((nl = strchr(p, '\n')) != NULL) {
        *nl = 0;
        on_line(p, (int)strlen(p));
        lines++;
        p = nl + 1;
    }
    int rest = (int)strlen(p);
    memmove(buf, p, (size_t)rest + 1);
    *len = rest;
    return lines;
}
