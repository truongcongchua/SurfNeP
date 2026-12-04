// TODO: tự #include các thư viện cần dùng (gợi ý: arpa/inet, stdio, stdlib, string, sys/socket, sys/wait, signal, unistd)

void signal_handler(int signum) {
    // TODO: while (waitpid(-1, NULL, WNOHANG) > 0);
}

void session(int fd) {
    // TODO: biến cục bộ: bộ đệm dòng, sum (long long), cnt; gửi "READY\n"
    //       vòng recv -> tách dòng -> xử lý lệnh -> phản hồi; thoát khi QUIT hoặc client đóng
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    // TODO: signal(SIGCHLD, signal_handler); socket -> bind -> listen
    // TODO: vòng accept: fork(); con: close(listener), session(fd), close(fd), exit(0); cha: close(fd)
    return 0;
}
