// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Một socket UDP (SOCK_DGRAM): vòng lặp recvfrom -> xử lý -> sendto về đúng địa chỉ người gửi.
    // Phiên đăng nhập gắn với ĐỊA CHỈ người gửi (IP + cổng), tối đa 32 phiên; lịch khám gắn với BỆNH NHÂN.
    return 0;
}
