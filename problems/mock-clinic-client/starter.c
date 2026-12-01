// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, sys/select)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: inet_addr(argv[1]) (INADDR_NONE -> báo lỗi, thoát mã khác 0); socket(AF_INET, SOCK_DGRAM, ...)
    // TODO: mỗi dòng bàn phím (bỏ '\n', '\r'; dòng trống bỏ qua): sendto, chờ 1 giây bằng select
    //       không có phản hồi thì gửi lại, tối đa 3 lần gửi; vẫn không có thì in TIMEOUT
    // TODO: in nguyên datagram phản hồi; QUIT thì thoát sau phản hồi (hoặc TIMEOUT)
    return 0;
}
