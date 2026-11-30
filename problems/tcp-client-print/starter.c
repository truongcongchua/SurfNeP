// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket, inet_addr(argv[1]), connect như tcp_client.c (lỗi -> perror + thoát mã khác 0)
    // TODO: lặp recv; mỗi lần nhận n byte thì fwrite(buffer, 1, n, stdout) rồi fflush(stdout)
    // TODO: recv trả <= 0 -> close + return 0
    return 0;
}
