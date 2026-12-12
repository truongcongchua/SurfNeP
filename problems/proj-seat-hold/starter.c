// Server của bài proj-search + giữ ghế có thời hạn: ./server <cổng> <max_clients> <hold_seconds> <log_file> <now>
// Chép bài proj-search làm nền, rồi thêm:
//   - mảng ghế đang giữ cho từng chuyến/hạng; bảng đơn (HOLD / EXPIRED); bảng thông báo (id 1, 2, 3...);
//   - BOOK (nguyên tử, 7 + 5n trường), ORDER; SEARCH/SEATMAP tính cả ghế đang giữ;
//   - luồng nền: mỗi ~100 ms quét đơn hết hạn (nhả ghế, tạo thông báo) rồi gửi PUSH|ORDER|id|EXPIRED|notification id|nội dung cho chủ đơn đang online;
//   - các lệnh trên cũng quét ở đầu lệnh để thấy ngay trạng thái hết hạn; phản hồi nhiều dòng gửi trong MỘT lần giữ send_mutex.
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
    if (argc < 6) {
        fprintf(stderr, "Usage: %s <port> <max_clients> <hold_seconds> <log_file> <now>\n", argv[0]);
        return 1;
    }
    // TODO
    return 0;
}
