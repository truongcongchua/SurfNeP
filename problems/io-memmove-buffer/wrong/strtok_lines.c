// SAI có chủ đích: dùng strchr/strlen (dừng ở byte 0x00) và không giữ phần dư chuẩn.
#include <string.h>

int feed(char *buf, int *buffered_len, int buf_cap, const char *data, int data_len, void (*on_line)(const char *line, int line_len)) {
    (void)buf_cap;
    memcpy(buf + *buffered_len, data, (size_t)data_len);
    *buffered_len += data_len;
    buf[*buffered_len] = 0;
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
    *buffered_len = rest;
    return lines;
}
