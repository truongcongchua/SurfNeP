// Lời giải mẫu: lặp read, mỗi lần đọc tiếp tại buf + got với n - got byte; read trả 0 thì dừng.
#include <sys/types.h>
#include <unistd.h>

ssize_t readn(int fd, void *buf, size_t n) {
    size_t got = 0;
    while (got < n) {
        ssize_t r = read(fd, (char *)buf + got, n - got);
        if (r < 0) return -1;
        if (r == 0) break;
        got += (size_t)r;
    }
    return (ssize_t)got;
}
