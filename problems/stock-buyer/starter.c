// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s <ip> <port> <k>\n", argv[0]);
        return 1;
    }
    // TODO: kiểm tra argv[3]: 1..4 chữ số '0'..'9', giá trị >= 1 (sai -> stderr, return 1, CHƯA connect)
    // TODO: socket, inet_addr(argv[1]), connect (lỗi -> perror, return 1)

    // TODO: vòng mua: send "BUY <k>\n"; đọc ĐỦ MỘT DÒNG trả lời (gom byte tới '\n');
    //       "OK <số>" -> orders++, printf("ORDER %ld: +%ld LEFT %ld\n", ...) + fflush(stdout), mua tiếp;
    //       "SOLDOUT" -> thoát vòng; khác đi hoặc server đóng -> stderr, return 2

    // TODO: gửi "LEFT\n" đọc "LEFT <số>"; gửi "MINE\n" đọc "MINE <số>"; gửi "QUIT\n" đọc "BYE"; close

    // TODO: mine != orders * k -> printf("MISMATCH mine=%ld expected=%ld\n", ...), return 3
    //       ngược lại printf("DONE orders=%ld tickets=%ld left=%ld\n", ...), return 0
    return 0;
}
