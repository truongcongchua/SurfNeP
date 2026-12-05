// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> bind -> listen; vòng lặp accept (như tcp_server.c)
    // TODO: mỗi client: bộ đệm riêng + biến đếm k = 0, rồi lặp:
    //   - recv thêm vào cuối bộ đệm; <= 0 thì đóng client (bỏ dòng dở)
    //   - trong bộ đệm còn '\n' thì cắt một dòng, bỏ '\r' cuối, xử lý:
    //       "QUIT" -> gửi "BYE\n" rồi đóng; còn lại -> k++, gửi "<k> <viết hoa>\n"
    //   - dồn phần dư (chưa có '\n') về đầu bộ đệm
    return 0;
}
