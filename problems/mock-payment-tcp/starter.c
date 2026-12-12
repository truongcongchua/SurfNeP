// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Tài khoản: user01..user32 (mật khẩu 123456) và bank (mật khẩu bank123) khai báo thẳng trong chương trình.
    // Tối đa 32 client cùng lúc; đơn hàng (mảng: chủ, số tiền, trạng thái) dùng chung mọi kết nối và KHÔNG bị xóa khi client rời đi.
    // Dùng pthread thì "cấp mã đơn mới" và "đổi trạng thái đơn" phải nằm trọn trong một vùng khoá.
    return 0;
}
