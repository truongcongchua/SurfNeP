// Server tổng hợp: ./server <cổng> <max_clients> <hold_seconds> <log_file> <now> <cổng HTTP> <khóa bí mật>
// Chép lời giải của proj-notify (cổng ứng dụng) + proj-http-listener (cổng HTTP) + proj-vnpay-sign/proj-ipn (ký, IPN có chữ ký),
// rồi thêm PAY (HOLD -> PENDING_PAYMENT, link đã ký) và PUSH|TICKET khi đơn PAID. Xem đề.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc < 8) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file> <now> <http_port> <secret>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
