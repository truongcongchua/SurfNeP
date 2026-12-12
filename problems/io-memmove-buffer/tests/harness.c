// Harness của bộ chấm cho bài io-memmove-buffer.
// stdin: dòng đầu "chunk seed" (chunk = 0: mảnh ngẫu nhiên 1..40 byte; chunk > 0: mảnh cố định, tối đa 256),
// phần còn lại là dữ liệu thô. Mỗi dòng nhận được in "<độ dài>:<nội dung>", cuối cùng in "LEFT <n> [<nội dung dư>]".
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CAP 512

int feed(char *buf, int *leftover_len, int buf_cap, const char *data, int data_len, void (*on_line)(const char *line, int line_len));

static int delivered;

static void show(const char *s, int n) {
    for (int i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '\n') fputs("\\n", stdout);
        else if (c == '\r') fputs("\\r", stdout);
        else if (c == 0) fputs("\\0", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

static void on_line(const char *line, int len) {
    delivered++;
    printf("%d:", len);
    show(line, len);
    if (line[len] != 0) fputs(" NOT_TERMINATED", stdout);
    putchar('\n');
}

int main(void) {
    size_t chunk;
    unsigned seed = 1;
    char head[128];
    if (!fgets(head, sizeof head, stdin)) return 2;
    if (sscanf(head, "%zu %u", &chunk, &seed) < 1 || chunk > 256) return 2;
    static char data[1 << 20];
    size_t total = fread(data, 1, sizeof data, stdin);

    char buf[CAP];
    memset(buf, 0xAA, sizeof buf);
    int len = 0;
    for (size_t i = 0; i < total;) {
        size_t want = chunk;
        if (want == 0) {
            seed = seed * 1103515245u + 12345u;
            want = 1 + (seed >> 16) % 40;
        }
        size_t n = total - i < want ? total - i : want;
        delivered = 0;
        int r = feed(buf, &len, CAP, data + i, (int)n, on_line);
        if (r != delivered) printf("BAD_RETURN %d %d\n", r, delivered);
        if (len < 0 || len >= CAP) {
            printf("BAD_LEN %d\n", len);
            return 0;
        }
        i += n;
    }
    printf("LEFT %d [", len);
    show(buf, len);
    printf("]\n");
    return 0;
}
