// TODO: tự #include các thư viện cần dùng (gợi ý: signal, stdio, stdlib, string, unistd, arpa/inet, sys/socket)

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <server_ip> <port>\n", argv[0]);
        return 1;
    }
    // TODO: connect (lỗi: in stderr, thoát mã khác 0). Server KHÔNG gửi lời chào: đừng chờ đọc trước.
    // TODO: vòng lặp: fgets từ bàn phím.
    //       - Dòng đúng dạng "WAIT ORDxxxx n" (n = 1..60): KHÔNG gửi dòng này. Gửi "STATUS ORDxxxx", đọc một dòng phản hồi;
    //         còn PENDING và chưa quá n lần hỏi thêm thì sleep(1) rồi hỏi lại; cuối cùng in đúng MỘT dòng (phản hồi cuối).
    //       - Dòng khác: gửi nguyên văn (đủ '\n') -> đọc ĐÚNG MỘT dòng phản hồi -> in.
    //       QUIT: thoát sau phản hồi; server đóng/reset: thoát mã 0
    return 0;
}
