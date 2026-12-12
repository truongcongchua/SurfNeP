// Server HTTP xử lý IPN của VNPAY: ./server <cổng HTTP> <khóa bí mật>; đơn mẫu đọc từ orders.txt
// Chép phần HTTP của proj-http-listener (mỗi kết nối một luồng) và phần ký của proj-vnpay-sign (urlencode, vnpay_verify),
// rồi viết /vnpay/ipn theo thứ tự: chữ ký (97) -> đơn (01) -> số tiền (04) -> đã PAID (02) -> xử lý (00), trong MỘT lần khóa mutex.
// HMAC-SHA512: xem phụ lục trong đề.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc < 3) {
        fprintf(stderr, "Usage: %s <http_port> <secret>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
