// SAI có chủ đích: gọi read đúng một lần rồi trả về những gì đọc được.
#include <sys/types.h>
#include <unistd.h>

ssize_t readn(int fd, void *buf, size_t n) {
    return read(fd, buf, n);
}
