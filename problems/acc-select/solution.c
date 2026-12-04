// Lời giải mẫu: select() + một cấu trúc riêng cho mỗi client (fd, bộ đệm dòng, tổng, bộ đếm).
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

#define BUF_SIZE 1024
#define MAX_CLIENTS 64

typedef struct {
    int fd;                 // -1 = ô trống
    char buf[BUF_SIZE];     // phần dòng chưa trọn
    int len;
    long long sum;
    int cnt;
} Client;

Client clients[MAX_CLIENTS];

static int valid_number(const char *s) {
    const char *p = s;
    if (*p == '-') p++;
    int digits = 0;
    while (*p >= '0' && *p <= '9') { p++; digits++; }
    if (*p != 0 || digits < 1 || digits > 10) return 0;
    long long v = atoll(s);
    return v >= -1000000000LL && v <= 1000000000LL;
}

// Xử lý một dòng của client c. Trả về 1 nếu phải đóng kết nối (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n > 0 && line[n - 1] == '\r') line[--n] = 0;
    char out[64];
    int quit = 0;
    if (!strcmp(line, "SUM")) sprintf(out, "SUM %lld\n", c->sum);
    else if (!strcmp(line, "COUNT")) sprintf(out, "COUNT %d\n", c->cnt);
    else if (!strcmp(line, "RESET")) { c->sum = 0; c->cnt = 0; strcpy(out, "OK 0\n"); }
    else if (!strcmp(line, "QUIT")) { strcpy(out, "BYE\n"); quit = 1; }
    else if (!strncmp(line, "ADD ", 4) && valid_number(line + 4)) {
        c->sum += atoll(line + 4);
        c->cnt++;
        sprintf(out, "OK %lld\n", c->sum);
    } else strcpy(out, "ERR\n");
    send(c->fd, out, strlen(out), 0);
    return quit;
}

static void drop(Client *c) {
    close(c->fd);
    c->fd = -1;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        printf("Usage: %s <port>\n", argv[0]);
        return 1;
    }
    for (int i = 0; i < MAX_CLIENTS; i++) clients[i].fd = -1;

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

    fd_set read_fds;
    while (1) {
        FD_ZERO(&read_fds);
        FD_SET(listener, &read_fds);
        int max_fd = listener;
        for (int i = 0; i < MAX_CLIENTS; i++) {
            if (clients[i].fd < 0) continue;
            FD_SET(clients[i].fd, &read_fds);
            if (clients[i].fd > max_fd) max_fd = clients[i].fd;
        }
        if (select(max_fd + 1, &read_fds, NULL, NULL, NULL) < 0) continue;

        if (FD_ISSET(listener, &read_fds)) {
            int fd = accept(listener, NULL, NULL);
            if (fd >= 0) {
                int slot = -1;
                for (int i = 0; i < MAX_CLIENTS && slot < 0; i++)
                    if (clients[i].fd < 0) slot = i;
                if (slot < 0) {
                    close(fd);
                } else {
                    clients[slot].fd = fd;
                    clients[slot].len = 0;
                    clients[slot].sum = 0;  // ô tái sử dụng phải bắt đầu lại từ 0
                    clients[slot].cnt = 0;
                    send(fd, "READY\n", 6, 0);
                }
            }
        }

        for (int i = 0; i < MAX_CLIENTS; i++) {
            Client *c = &clients[i];
            if (c->fd < 0 || !FD_ISSET(c->fd, &read_fds)) continue;
            int k = recv(c->fd, c->buf + c->len, BUF_SIZE - 1 - c->len, 0);
            if (k <= 0) {  // client đóng (0) hoặc lỗi (-1)
                drop(c);
                continue;
            }
            c->len += k;
            c->buf[c->len] = 0;
            char *start = c->buf, *nl;
            int quit = 0;
            while (!quit && (nl = strchr(start, '\n')) != NULL) {
                *nl = 0;
                quit = handle(c, start);
                start = nl + 1;
            }
            if (quit) {
                drop(c);
                continue;
            }
            c->len -= start - c->buf;
            memmove(c->buf, start, c->len);
            if (c->len == BUF_SIZE - 1) c->len = 0;  // dòng quá dài: bỏ
        }
    }
}
