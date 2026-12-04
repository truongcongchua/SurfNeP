// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

typedef struct {
    struct sockaddr_in addr;   // địa chỉ nguồn (IP + cổng) của client
    int used;
    int slot;                  // số thứ tự 1..N
} Session;

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    (void)limit;
    // TODO: socket(AF_INET, SOCK_DGRAM, 0) -> bind
    // TODO: vòng lặp: recvfrom (lấy địa chỉ người gửi), bỏ '\n' / '\r' cuối, tìm phiên theo (IP, cổng)
    // TODO: HELLO / SAY <text> / COUNT / BYE; mỗi datagram trả lời bằng MỘT datagram gửi tới ĐÚNG địa chỉ người gửi (sendto)
    return 0;
}
