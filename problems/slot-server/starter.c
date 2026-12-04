// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, arpa/inet, sys/socket, sys/select)

#define BUF_SIZE 1024

// Bảng chỗ: slot_fd[i] là fd của client đang giữ chỗ số i + 1 (-1 = trống). Mỗi client cần bộ đệm dòng riêng.
int slot_fd[64];

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    (void)limit;
    // TODO: socket -> bind -> listen
    // TODO: accept: tìm chỗ trống NHỎ NHẤT; có thì gửi "SLOT <số chỗ>\n", hết thì gửi "FULL\n" rồi close
    // TODO: WHO -> "YOU <số chỗ>"; LIST -> "USED <các số chỗ đang có người, tăng dần, cách nhau dấu cách>"; QUIT -> "BYE" rồi đóng; khác -> "ERR"
    return 0;
}
