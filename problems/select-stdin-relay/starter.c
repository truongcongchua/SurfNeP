// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, unistd, arpa/inet, sys/socket, sys/select)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket, inet_addr(argv[1]), connect như tcp_client.c (lỗi -> perror + thoát mã khác 0)
    // TODO: vòng lặp: FD_ZERO, FD_SET(STDIN_FILENO), FD_SET(socket), select(max_fd + 1, ...)
    // TODO: socket sẵn sàng -> recv, fwrite ra stdout, fflush; recv <= 0 -> thoát
    // TODO: stdin sẵn sàng -> read(STDIN_FILENO), send đúng n byte; read <= 0 -> thoát
    return 0;
}
