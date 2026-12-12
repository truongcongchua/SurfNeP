// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, time, unistd)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <T>\n", argv[0]);
        return 1;
    }
    // T = số giây giữ ghế (argv[2], 1..3600). Dùng đồng hồ thật có độ phân giải dưới 1 giây (clock_gettime hoặc gettimeofday), KHÔNG dùng time().
    // Danh sách user01..user32 (mật khẩu 123456) khai báo thẳng; 2 chuyến VN101 (9 ghế), VJ202 (4 ghế) khai báo thẳng.
    // Mỗi lượt giữ: chủ, chuyến, danh sách ghế, trạng thái (HELD/PAID/EXPIRED/đã nhả), thời điểm hết hạn.
    // Trước MỖI lệnh: đổi mọi lượt HELD có hạn <= bây giờ thành EXPIRED. Khi client rời đi: lượt HELD của họ biến mất.
    return 0;
}
