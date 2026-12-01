// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket, inet_addr(argv[1]), connect như tcp_client.c (lỗi -> perror + thoát mã khác 0)
    // TODO: send "LIST\n"
    // TODO: viết hàm read_line: tách từng dòng từ luồng recv, giữ phần dư cho lần sau
    // TODO: in dòng đầu; nếu bắt đầu bằng "200" thì in tiếp các dòng cho tới (và gồm) dòng "END"
    // TODO: close, return 0
    return 0;
}
