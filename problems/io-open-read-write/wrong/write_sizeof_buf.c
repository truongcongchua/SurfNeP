// SAI có chủ đích: ghi sizeof buf byte thay vì số byte read vừa trả về, nên dst dài hơn src ở khối cuối.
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
        if (write(out, buf, sizeof buf) < 0) break;
        total += n;
    }
    close(in);
    close(out);
    return total;
}
