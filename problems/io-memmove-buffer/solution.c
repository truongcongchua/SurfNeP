// Lời giải mẫu: memcpy nối vào cuối, memchr tìm '\n', memmove dời phần dư (nguồn và đích chồng lấn).
#include <string.h>

int feed(char *buf, int *leftover_len, int buf_cap, const char *data, int data_len, void (*on_line)(const char *line, int line_len)) {
    (void)buf_cap;
    memcpy(buf + *leftover_len, data, (size_t)data_len);
    *leftover_len += data_len;
    int start = 0, lines = 0;
    for (;;) {
        char *nl = memchr(buf + start, '\n', (size_t)(*leftover_len - start));
        if (!nl) break;
        int line_len = (int)(nl - (buf + start));
        *nl = 0;
        on_line(buf + start, line_len);
        lines++;
        start = (int)(nl - buf) + 1;
    }
    memmove(buf, buf + start, (size_t)(*leftover_len - start));
    *leftover_len -= start;
    return lines;
}
