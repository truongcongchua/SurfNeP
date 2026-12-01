// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket, inet_addr(argv[1]), connect (lỗi -> perror + thoát mã khác 0)
    // TODO: đọc dòng chào của server, in ra; nếu không phải 200 thì close + thoát mã 0
    // TODO: vòng lặp: fgets từ bàn phím -> gửi (đủ '\n') -> đọc đủ phản hồi -> in
    //       (SEARCH <từ khoá> / MYBOOKS thành công: đọc tới dòng END; QUIT: thoát sau phản hồi)
    // Gợi ý: dùng lại client của Thi thử 4, chỉ khác cách nhận ra lệnh nhiều dòng.
    return 0;
}
