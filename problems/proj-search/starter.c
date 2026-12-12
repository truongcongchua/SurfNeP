// Server của bài proj-auth-session + tra cứu chuyến bay: ./server <cổng> <max_clients> <hold_seconds> <log_file> <now>
// Chép bài proj-auth-session làm nền, rồi thêm:
//   - đọc flights.txt lúc khởi động (cột: id hãng số-hiệu từ đến giờ-đi số-phút trạng-thái ghế-pt giá-pt ghế-tg giá-tg ghế-đã-có-người);
//   - SEARCH (10 trường), COMPARE (7), SEATMAP (4) cho cả READY lẫn AUTHENTICATED;
//   - phản hồi 101: dựng cả "RES|id|101|OK|n" và n dòng ROW vào một bộ đệm rồi gửi bằng MỘT lần gửi.
#include <ctype.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

int main(int argc, char *argv[]) {
    if (argc < 6) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file> <now>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
