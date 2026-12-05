// Harness của bộ chấm cho bài io-readn.
// stdin: dòng 1 "chunk delay_ms seed" (chunk = 0: mảnh ngẫu nhiên 1..32 byte); dòng 2 là dãy kích thước n1 n2 ...;
// phần còn lại là dữ liệu thô mà tiến trình ghi sẽ đẩy vào pipe.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

ssize_t readn(int fd, void *buf, size_t n);

static unsigned long long fnv(const unsigned char *b, size_t n) {
    unsigned long long h = 1469598103934665603ULL;
    for (size_t i = 0; i < n; i++) {
        h ^= b[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static void show(const unsigned char *s, size_t n) {
    for (size_t i = 0; i < n; i++) {
        unsigned char c = s[i];
        if (c == '\n') fputs("\\n", stdout);
        else if (c == '\r') fputs("\\r", stdout);
        else if (c == 0) fputs("\\0", stdout);
        else if (c < 32 || c > 126) printf("\\x%02x", c);
        else putchar(c);
    }
}

int main(void) {
    size_t chunk;
    int delay;
    unsigned seed = 1;
    char head[128];
    if (!fgets(head, sizeof head, stdin)) return 2;
    if (sscanf(head, "%zu %d %u", &chunk, &delay, &seed) < 2) return 2;
    static char sizes_line[8192];
    if (!fgets(sizes_line, sizeof sizes_line, stdin)) return 2;
    static unsigned char data[1 << 20];
    size_t len = fread(data, 1, sizeof data, stdin);

    int fds[2];
    if (pipe(fds) != 0) return 2;
    pid_t pid = fork();
    if (pid == 0) {  // tiến trình ghi
        close(fds[0]);
        for (size_t i = 0; i < len;) {
            size_t want = chunk;
            if (want == 0) {
                seed = seed * 1103515245u + 12345u;
                want = 1 + (seed >> 16) % 32;
            }
            size_t n = len - i < want ? len - i : want;
            if (write(fds[1], data + i, n) < 0) _exit(1);
            i += n;
            if (delay) usleep((useconds_t)delay * 1000);
        }
        close(fds[1]);
        _exit(0);
    }
    close(fds[1]);

    char *p = sizes_line;
    for (;;) {
        char *end;
        long n = strtol(p, &end, 10);
        if (end == p) break;
        p = end;
        unsigned char *buf = malloc((size_t)n + 16);
        memset(buf, 0xAA, (size_t)n + 16);
        ssize_t r = readn(fds[0], buf, (size_t)n);
        printf("want=%ld got=%zd", n, r);
        if (r > 0) {
            printf(" hash=%016llx head=", fnv(buf, (size_t)r));
            show(buf, (size_t)(r < 16 ? r : 16));
        }
        int bad = 0;
        for (size_t i = (size_t)n; i < (size_t)n + 16; i++) bad |= buf[i] != 0xAA;
        if (bad) printf(" OVERFLOW");
        putchar('\n');
        free(buf);
    }
    unsigned char one[4];
    ssize_t r = readn(fds[0], one, 1);
    printf("tail got=%zd\n", r);
    close(fds[0]);
    waitpid(pid, NULL, 0);
    return 0;
}
