#include <string.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
int feed(char *buf, int *len, int cap, const char *data, int n, void (*on_line)(const char *line, int len)) {
    // TODO: nối data vào cuối buf (memcpy), tìm từng '\n' (memchr),
    //       gọi on_line(line, L) với line[L] == '\0', rồi dời phần dư lên đầu buf (memmove)
    (void)buf; (void)len; (void)cap; (void)data; (void)n; (void)on_line;
    return 0;
}
