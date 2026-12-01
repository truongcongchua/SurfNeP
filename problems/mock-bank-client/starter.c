// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: connect; đọc và in dòng chào (không bắt đầu bằng 200 thì thoát mã 0)
    // TODO: vòng lặp: fgets từ bàn phím -> gửi nguyên văn (đủ '\n') -> đọc đủ phản hồi -> in
    //       HISTORY thành công: dòng đầu "200 OK <k>", rồi đọc đúng k dòng nữa; QUIT: thoát sau phản hồi
    return 0;
}
