// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, ctype, stdio, stdlib, string, sys/select hoặc pthread, sys/socket, unistd)

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // Dữ liệu sách (mã, tên, số bản) khai báo thẳng trong chương trình.
    // Tối đa 32 client cùng lúc; sách đang mượn gắn với BẠN ĐỌC (sv01..sv32), đăng nhập gắn với KẾT NỐI.
    return 0;
}
