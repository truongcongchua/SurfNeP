// Lời giải mẫu: select() + bộ đệm dòng riêng cho mỗi client + kho dùng chung, trạng thái đăng nhập riêng mỗi kết nối.
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define MAX_FD_CLIENTS 64
#define BUF_SIZE 4096
#define NPROD 3

typedef struct {
    int fd;
    int logged_in;
    char buf[BUF_SIZE];
    size_t len;
} Client;

static Client cl[MAX_FD_CLIENTS];
static int nclients;

static const char *pid[NPROD] = {"P01", "P02", "P03"};
static const char *pname[NPROD] = {"Mouse", "Keyboard", "Monitor"};
static const long price[NPROD] = {100000, 200000, 2000000};
static long stock[NPROD] = {10, 20, 5};

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int valid_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return 0;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return 0;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return n >= 1 && n <= 32;
}

// 1-9 chữ số, giá trị >= 1; trả về 0 nếu không hợp lệ
static long parse_qty(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static int find_product(const char *id) {
    for (int i = 0; i < NPROD; i++)
        if (strcmp(id, pid[i]) == 0) return i;
    return -1;
}

// Trả về 0 nếu phải đóng client (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char *tok[4], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    char out[512];

    if (nt == 2 && !strcmp(cmd, "LOGIN")) {
        if (valid_user(tok[1])) {
            c->logged_in = 1;
            reply(c->fd, "200 OK");
        } else {
            reply(c->fd, "403 INVALID_ACCOUNT");
        }
    } else if (nt == 1 && !strcmp(cmd, "LIST")) {
        if (!c->logged_in) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else {
            // Cả phản hồi ghép vào một bộ đệm rồi gửi một lần (kho không đổi giữa chừng khi một luồng/tiến trình đơn)
            char all[512] = "200 OK\n";
            for (int i = 0; i < NPROD; i++) {
                snprintf(out, sizeof out, "%s|%s|%ld|%ld\n", pid[i], pname[i], price[i], stock[i]);
                strcat(all, out);
            }
            strcat(all, "END");
            reply(c->fd, all);
        }
    } else if (nt == 3 && !strcmp(cmd, "ORDER")) {
        long q = parse_qty(tok[2]);
        int p = find_product(tok[1]);
        if (q == 0) {
            reply(c->fd, "400 BAD_REQUEST");
        } else if (!c->logged_in) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else if (p < 0) {
            reply(c->fd, "404 PRODUCT_NOT_FOUND");
        } else if (q > stock[p]) {
            reply(c->fd, "409 INSUFFICIENT_STOCK");
        } else {
            stock[p] -= q;
            snprintf(out, sizeof out, "200 OK %ld", q * price[p]);
            reply(c->fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "QUIT")) {
        reply(c->fd, "200 OK");
        return 0;
    } else {
        reply(c->fd, "400 BAD_REQUEST");
    }
    return 1;
}

static void drop(Client *c) {
    close(c->fd);
    c->fd = -1;
    nclients--;
}

int main(int argc, char *argv[]) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <port>\n", argv[0]);
        return 1;
    }
    for (int i = 0; i < MAX_FD_CLIENTS; i++) cl[i].fd = -1;
    int ls = socket(AF_INET, SOCK_STREAM, 0);
    int yes = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons(atoi(argv[1]));
    if (bind(ls, (struct sockaddr *)&addr, sizeof addr) < 0 || listen(ls, 64) < 0) {
        perror("bind/listen");
        return 1;
    }
    for (;;) {
        fd_set rd;
        FD_ZERO(&rd);
        FD_SET(ls, &rd);
        int maxfd = ls;
        for (int i = 0; i < MAX_FD_CLIENTS; i++)
            if (cl[i].fd >= 0) {
                FD_SET(cl[i].fd, &rd);
                if (cl[i].fd > maxfd) maxfd = cl[i].fd;
            }
        if (select(maxfd + 1, &rd, NULL, NULL, NULL) < 0) continue;
        if (FD_ISSET(ls, &rd)) {
            int fd = accept(ls, NULL, NULL);
            if (fd >= 0 && nclients >= MAX_CLIENTS) {
                reply(fd, "503 SERVER_BUSY");
                close(fd);
            } else if (fd >= 0) {
                for (int i = 0; i < MAX_FD_CLIENTS; i++)
                    if (cl[i].fd < 0) {
                        cl[i].fd = fd;
                        cl[i].len = 0;
                        cl[i].logged_in = 0;
                        nclients++;
                        reply(fd, "200 OK");
                        break;
                    }
            }
        }
        for (int i = 0; i < MAX_FD_CLIENTS; i++) {
            Client *c = &cl[i];
            if (c->fd < 0 || !FD_ISSET(c->fd, &rd)) continue;
            ssize_t k = recv(c->fd, c->buf + c->len, BUF_SIZE - 1 - c->len, 0);
            if (k <= 0) {
                drop(c);
                continue;
            }
            c->len += (size_t)k;
            c->buf[c->len] = 0;
            char *start = c->buf, *nl;
            int alive = 1;
            while (alive && (nl = strchr(start, '\n'))) {
                *nl = 0;
                alive = handle(c, start);
                start = nl + 1;
            }
            if (!alive) {
                drop(c);
                continue;
            }
            c->len -= (size_t)(start - c->buf);
            memmove(c->buf, start, c->len);
            if (c->len == BUF_SIZE - 1) c->len = 0;  // dòng dài bất thường: bỏ
        }
    }
}
