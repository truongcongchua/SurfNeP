// TODO: tự #include các thư viện cần dùng (gợi ý: stdio, stdlib, string, unistd, signal, arpa/inet, sys/socket, sys/wait)

#define BUF_SIZE 4096

// Gợi ý: tiến trình CHA phải biết còn bao nhiêu con đang sống. Con kết thúc -> SIGCHLD -> handler waitpid trong vòng while.
// Dùng hai biến mà mỗi biến chỉ MỘT bên ghi: started (vòng accept) và reaped (handler); đang phục vụ = started - reaped.
volatile int started = 0, reaped = 0;

void signal_handler(int signum) {
    // TODO: while (waitpid(-1, NULL, WNOHANG) > 0) reaped++;
}

void session(int fd) {
    // TODO: gửi "WELCOME\n"; vòng recv + ghép dòng; QUIT -> BYE; PING -> PONG; dòng khác -> ECHO <dòng>
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    (void)limit;
    // TODO: signal(SIGCHLD, signal_handler); socket -> bind -> listen
    // TODO: vòng accept: nếu started - reaped >= limit thì gửi "FULL\n" và close; ngược lại fork
    //       con: close(listener), session(fd), close(fd), exit(0)    cha: close(fd), started++
    return 0;
}
