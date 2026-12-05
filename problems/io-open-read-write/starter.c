#include <fcntl.h>
#include <unistd.h>

// Không viết main(): bộ chấm có main riêng gọi hàm này.
long fd_copy(const char *src, const char *dst) {
    // TODO: open(src, O_RDONLY); lỗi thì trả -1
    // TODO: open(dst, O_WRONLY | O_CREAT | O_TRUNC, 0644); lỗi thì close(src) rồi trả -1
    // TODO: while ((n = read(...)) > 0) write đúng n byte (vòng lặp nếu write ghi thiếu); close cả hai
    (void)src; (void)dst;
    return -1;
}
