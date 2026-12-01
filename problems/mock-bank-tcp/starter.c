// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Dữ liệu tài khoản (số tài khoản, PIN, số dư) khai báo thẳng trong chương trình.
    // Tối đa 32 client cùng lúc; số dư và lịch sử gắn với TÀI KHOẢN, đăng nhập gắn với KẾT NỐI.
    // Dùng pthread thì một lệnh TRANSFER phải đổi cả hai tài khoản trong cùng một vùng khoá.
    return 0;
}
