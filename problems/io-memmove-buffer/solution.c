// Lời giải mẫu: memcpy nối vào cuối, memchr tìm '\n', memmove dời phần dư (nguồn và đích chồng lấn).
#include <string.h>

int feed(char *buf, int *len, int cap, const char *data, int n, void (*on_line)(const char *line, int len)) {
    (void)cap;
    memcpy(buf + *len, data, (size_t)n);
    *len += n;
    int start = 0, lines = 0;
    for (;;) {
        char *nl = memchr(buf + start, '\n', (size_t)(*len - start));
        if (!nl) break;
        int L = (int)(nl - (buf + start));
        *nl = 0;
        on_line(buf + start, L);
        lines++;
        start = (int)(nl - buf) + 1;
    }
    memmove(buf, buf + start, (size_t)(*len - start));
    *len -= start;
    return lines;
}
