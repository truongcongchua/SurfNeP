// Lời giải mẫu: mỗi client một tiến trình con (fork); trạng thái riêng nằm ngay trong biến cục bộ của con.
#include <arpa/inet.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

#define BUF_SIZE 1024

// Như forking_server.c: thu dọn MỌI tiến trình con đã kết thúc (nhiều SIGCHLD có thể bị gộp làm một).
void signal_handler(int signum) {
    while (waitpid(-1, NULL, WNOHANG) > 0);
}

static int valid_number(const char *s) {
    const char *p = s;
    if (*p == '-') p++;
    int digits = 0;
    while (*p >= '0' && *p <= '9') { p++; digits++; }
    if (*p != 0 || digits < 1 || digits > 10) return 0;
    long long v = atoll(s);
    return v >= -1000000000LL && v <= 1000000000LL;
}

// Xử lý một dòng. Trả về 1 nếu phải đóng kết nối (QUIT).
static int handle(int fd, char *line, long long *sum, int *cnt) {
    size_t n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[--n] = 0;
    char out[64];
    int quit = 0;
    if (!strcmp(line, "SUM")) sprintf(out, "SUM %lld\n", *sum);
    else if (!strcmp(line, "COUNT")) sprintf(out, "COUNT %d\n", *cnt);
    else if (!strcmp(line, "RESET")) { *sum = 0; *cnt = 0; strcpy(out, "OK 0\n"); }
    else if (!strcmp(line, "QUIT")) { strcpy(out, "BYE\n"); quit = 1; }
    else if (!strncmp(line, "ADD ", 4) && valid_number(line + 4)) {
        *sum += atoll(line + 4);
        (*cnt)++;
        sprintf(out, "OK %lld\n", *sum);
    } else strcpy(out, "ERR\n");
    send(fd, out, strlen(out), 0);
    return quit;
}

// Phiên của một client (chạy trong tiến trình con).
static void session(int fd) {
    char buf[BUF_SIZE];
    int len = 0;
    long long sum = 0;
    int cnt = 0;
    send(fd, "READY\n", 6, 0);
    for (;;) {
        int k = recv(fd, buf + len, BUF_SIZE - 1 - len, 0);
        if (k <= 0) return;
        len += k;
        buf[len] = 0;
        char *start = buf, *nl;
        while ((nl = strchr(start, '\n')) != NULL) {
            *nl = 0;
            if (handle(fd, start, &sum, &cnt)) return;
            start = nl + 1;
        }
        len -= start - buf;
        memmove(buf, start, len);
        if (len == BUF_SIZE - 1) len = 0;  // dòng quá dài: bỏ
    }
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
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
        if (fd < 0) continue;
        if (fork() == 0) {
            close(listener);   // con không cần socket nghe
            session(fd);
            close(fd);
            exit(0);
        }
        close(fd);             // cha không cần socket của client
    }
}
