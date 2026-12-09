// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Danh sách user01..user32 (mật khẩu 123456) khai báo thẳng trong chương trình.
    // Tối đa 32 client cùng lúc; trạng thái 20 vị trí dùng chung mọi kết nối.
    // Dùng pthread thì "kiểm tra vị trí trống rồi chiếm" phải nằm trọn trong một vùng khoá.
    return 0;
}
