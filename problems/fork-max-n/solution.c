// Lời giải mẫu: mỗi client một tiến trình con; cha đếm số con đang sống bằng handler SIGCHLD.
#include <arpa/inet.h>
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

#define BUF_SIZE 4096

// Mỗi biến chỉ có MỘT bên ghi (started: vòng accept; reaped: handler SIGCHLD) nên không bị mất cập nhật.
// Số client đang được phục vụ = started - reaped.
volatile int started = 0;
volatile int reaped = 0;

// Mỗi con kết thúc thì trả lại một chỗ. waitpid trong vòng while vì nhiều SIGCHLD có thể bị gộp làm một.
void signal_handler(int signum) {
    while (waitpid(-1, NULL, WNOHANG) > 0) reaped++;
}

// Xử lý một dòng. Trả về 1 nếu phải đóng client (QUIT).
static int handle_line(int fd, char *line) {
    int n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[n - 1] = 0;
    char out[BUF_SIZE + 16];
    if (strcmp(line, "QUIT") == 0) {
        send(fd, "BYE\n", 4, 0);
        return 1;
    }
    if (strcmp(line, "PING") == 0) strcpy(out, "PONG\n");
    else sprintf(out, "ECHO %s\n", line);
    send(fd, out, strlen(out), 0);
    return 0;
}

// Phiên của một client (chạy trong tiến trình con).
static void session(int fd) {
    char buf[BUF_SIZE];
    int len = 0;
    send(fd, "WELCOME\n", 8, 0);
    for (;;) {
        int k = recv(fd, buf + len, BUF_SIZE - 1 - len, 0);
        if (k <= 0) return;
        len += k;
        buf[len] = 0;
        char *start = buf, *nl;
        while ((nl = strchr(start, '\n')) != NULL) {
            *nl = 0;
            if (handle_line(fd, start)) return;
            start = nl + 1;
        }
        len -= start - buf;
        memmove(buf, start, len);
        if (len == BUF_SIZE - 1) len = 0;
    }
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        printf("Usage: %s <port> <N>\n", argv[0]);
        return 1;
    }
    int limit = atoi(argv[2]);
    signal(SIGCHLD, signal_handler);

    int listener = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    int opt = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct sockaddr_in addr;
    addr.sin_family = AF_INET;
    addr.sin_port = htons(atoi(argv[1]));
    addr.sin_addr.s_addr = INADDR_ANY;
    if (bind(listener, (struct sockaddr *)&addr, sizeof(addr)) == -1) {
        perror("bind() failed");
        return 1;
    }
    if (listen(listener, 64) == -1) {
        perror("listen() failed");
        return 1;
    }

    while (1) {
        int fd = accept(listener, NULL, NULL);
        if (fd < 0) continue;  // bị SIGCHLD cắt ngang (EINTR) hoặc lỗi: thử lại
        if (started - reaped >= limit) {
            send(fd, "FULL\n", 5, 0);
            close(fd);
            continue;
        }
        pid_t pid = fork();
        if (pid == 0) {
            close(listener);
            session(fd);
            close(fd);
            exit(0);
        }
        close(fd);
        if (pid > 0) started++;
    }
}
