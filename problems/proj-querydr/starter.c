// Đối soát đơn VERIFYING bằng querydr: ./reconcile <cổng> <now>
// Đọc orders.txt (id giờ-tạo số-tiền trạng-thái giờ-lỗi-đầu-tiên|-), với mỗi đơn VERIFYING: một kết nối TCP tới 127.0.0.1:<cổng>,
// POST /querydr (JSON), đọc phản hồi theo Content-Length trong tối đa 3 giây TỔNG (poll với thời gian còn lại), rồi in "<id> <trạng thái> <giờ lỗi|->".
#include <arpa/inet.h>
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <port> <now>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
