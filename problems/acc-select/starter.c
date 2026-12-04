// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select, sys/socket, unistd)

typedef struct {
    int fd;               // -1 = ô trống
    // TODO: bộ đệm dòng + số byte đang giữ, tổng sum (long long), bộ đếm cnt
} Client;

Client clients[64];

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> bind -> listen
    // TODO: vòng lặp: FD_ZERO, FD_SET listener + mọi client, tính max_fd, select()
    //       - listener sẵn sàng: accept, tìm ô trống, RESET ô (sum, cnt, len), gửi "READY\n"
    //       - client sẵn sàng: recv vào bộ đệm riêng, tách từng dòng, xử lý lệnh, phản hồi
    return 0;
}
