// Server của bài proj-seat-hold + thông báo và quản trị chuyến bay: ./server <cổng> <max_clients> <hold_seconds> <log_file> <now>
// Chép bài proj-seat-hold làm nền, rồi thêm:
//   - đọc tickets.txt (số-vé tên-đăng-nhập flight-id trạng-thái) lúc khởi động;
//   - mọi lệnh ADMIN_*: kiểm tra trạng thái -> quyền (306) -> tên lệnh (301) -> số trường (302) -> giá trị (200) -> chuyến (210/211);
//   - ADMIN_FLIGHT: đổi trạng thái/giờ đi, tạo MỘT thông báo cho mỗi người có vé ISSUED (đúng thứ tự xuất hiện trong tickets.txt),
//     sau khi nhả khóa dữ liệu thì PUSH|FLIGHT cho người đang online (qua send_mutex của đúng kết nối đang giữ phiên);
//   - NOTIFICATIONS (101 + ROW, một lần gửi) và NOTIFY_READ.
#include <ctype.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char *argv[]) {
    if (argc < 6) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file> <now>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
