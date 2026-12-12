#include <string.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
int feed(char *buf, int *buffered_len, int buf_cap, const char *data, int data_len, void (*on_line)(const char *line, int line_len)) {
    // TODO: nối data vào cuối buf (memcpy), tìm từng '\n' (memchr),
    //       gọi on_line(line, line_len) với line[line_len] == '\0', rồi dời phần dư lên đầu buf (memmove)
    (void)buf; (void)buffered_len; (void)buf_cap; (void)data; (void)data_len; (void)on_line;
    return 0;
}
