// Lời giải mẫu: open/read/write/close; quyền 0644 và O_TRUNC; ghi lặp tới khi đủ; đóng fd ở mọi nhánh.
#include <fcntl.h>
#include <unistd.h>

long fd_copy(const char *src, const char *dst) {
    int in = open(src, O_RDONLY);
    if (in < 0) return -1;
    int out = open(dst, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (out < 0) {
        close(in);
        return -1;
    }
    char buf[4096];
    long total = 0;
    ssize_t n;
    while ((n = read(in, buf, sizeof buf)) > 0) {
        ssize_t off = 0;
        while (off < n) {
            ssize_t w = write(out, buf + off, (size_t)(n - off));
            if (w < 0) {
                close(in);
                close(out);
                return -1;
            }
            off += w;
        }
        total += n;
    }
    close(in);
    close(out);
    return n < 0 ? -1 : total;
}
