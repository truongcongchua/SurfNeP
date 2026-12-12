// Server của bài proj-seat-hold + cổng HTTP cho VNPAY:
//   ./server <cổng ứng dụng> <max_clients> <hold_seconds> <log_file> <now> <cổng HTTP>
// Chép bài proj-seat-hold làm nền, rồi thêm một luồng accept cho cổng HTTP (mỗi kết nối một luồng ngắn):
//   đọc tới \r\n\r\n (tối đa 8192 byte, SO_RCVTIMEO ~5 giây), kiểm tra dòng đầu, đường dẫn (404) rồi phương thức (405),
//   /vnpay/ipn?ref=&code= (JSON RspCode 00/01/02/99, đổi đơn HOLD -> PAID/FAILED trong một lần khóa, PUSH|ORDER cho chủ đơn),
//   /vnpay/return (chỉ hiển thị, không đổi đơn); log "HTTP <ip:cổng> <phương thức> <đường dẫn> <mã>" không có query.
#include <arpa/inet.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc < 7) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file> <now> <http_port>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
