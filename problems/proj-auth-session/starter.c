// Server của bài proj-log-server + tài khoản và phiên: ./server <cổng> <max_clients> <hold_seconds> <log_file>
// Chép bài proj-log-server làm nền, rồi thêm:
//   - bảng tài khoản trong bộ nhớ (tài khoản 0: admin / Admin@12345, is_admin = 1) và mutex bảo vệ;
//   - REGISTER, LOGIN, LOGOUT, RESUME trong dispatch (kiểm tra trạng thái -> số trường -> giá trị);
//   - mỗi tài khoản nhớ kết nối đang sở hữu phiên; LOGIN/RESUME mới thì gửi PUSH|SESSION|KICKED (MSG_DONTWAIT) rồi shutdown(fd, SHUT_RDWR) kết nối cũ;
//   - khi một kết nối kết thúc, gỡ nó khỏi phiên (nhưng KHÔNG hủy token).
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>

int main(int argc, char *argv[]) {
    if (argc < 5) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
