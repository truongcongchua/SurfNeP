#include <sys/types.h>
#include <unistd.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
ssize_t readn(int fd, void *buf, size_t n) {
    // TODO: vòng lặp đọc tiếp tới khi đủ n byte; read trả 0 thì dừng (trả số đã đọc); trả -1 thì trả -1
    (void)fd; (void)buf; (void)n;
    return -1;
}
