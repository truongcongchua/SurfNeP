// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/socket, unistd, pthread)

// Gợi ý chia hàm: check_login(line) đọc accounts.txt; run_command(fd, cmd) chạy
// system("{ cmd\n} > out_<id>.txt 2>&1"), đọc tệp, gửi "OUTPUT <n>\n" + n byte.
// CHÚ Ý: <id> phải KHÁC NHAU giữa các luồng (getpid() thì giống nhau!).

void *client_thread(void *arg) {
    // TODO: lấy fd từ arg, free(arg), phục vụ phiên (nhận dòng -> đăng nhập / chạy lệnh / exit), close(fd)
    return NULL;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: socket -> bind -> listen
    // TODO: vòng accept: malloc một int chứa fd, pthread_create, pthread_detach
    return 0;
}
