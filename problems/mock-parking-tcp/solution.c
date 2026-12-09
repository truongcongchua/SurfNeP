// Lời giải mẫu: select() + bộ đệm dòng riêng mỗi client; trạng thái bãi xe dùng chung mọi kết nối.
// Một luồng duy nhất nên "kiểm tra vị trí trống rồi chiếm" tự nhiên là nguyên tử (bản pthread phải khoá mutex).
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
#define NSLOTS 20
#define NUSERS 32

typedef struct {
    int fd;
    int user;  // 0..31: đã đăng nhập, -1: chưa
    int slot;  // 1..20: đang chiếm, 0: chưa
    char buf[BUF_SIZE];
    size_t len;
} Client;

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static int online[NUSERS];     // tài khoản đang đăng nhập ở đâu đó
static int owner[NSLOTS + 1];  // owner[s] = tài khoản đang chiếm vị trí s, -1: trống

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

// "user01".."user32" -> 0..31, không hợp lệ -> -1
static int find_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return -1;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return -1;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return (n >= 1 && n <= NUSERS) ? n - 1 : -1;
}

// 1-3 chữ số, giá trị 1..20; không hợp lệ -> 0
static int parse_slot(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 3) return 0;
    int v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return (v >= 1 && v <= NSLOTS) ? v : 0;
}

// Trả lại tài khoản và vị trí của client (khi QUIT hoặc mất kết nối).
static void release(Client *c) {
    if (c->user >= 0) online[c->user] = 0;
    if (c->slot) owner[c->slot] = -1;
    c->user = -1;
    c->slot = 0;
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

    if (nt == 3 && !strcmp(cmd, "LOGIN")) {
        int u = find_user(tok[1]);
        if (u < 0 || strcmp(tok[2], "123456") != 0) {
            reply(c->fd, "401 UNAUTHORIZED BAD_CREDENTIALS");
        } else if (c->user >= 0) {
            reply(c->fd, "409 CONFLICT ALREADY_LOGGED_IN");
        } else if (online[u]) {
            reply(c->fd, "409 CONFLICT ACCOUNT_IN_USE");
        } else {
            online[u] = 1;
            c->user = u;
            reply(c->fd, "200 OK");
        }
    } else if (nt == 1 && !strcmp(cmd, "LIST")) {
        if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else {
            int len = snprintf(out, sizeof out, "200 OK ");
            for (int s = 1; s <= NSLOTS; s++)
                len += snprintf(out + len, sizeof out - len, "%s%d:%s", s > 1 ? "," : "", s,
                                owner[s] >= 0 ? "OCCUPIED" : "FREE");
            reply(c->fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "MY_SLOT")) {
        if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else if (c->slot) {
            snprintf(out, sizeof out, "200 OK %d", c->slot);
            reply(c->fd, out);
        } else {
            reply(c->fd, "200 OK NONE");
        }
    } else if (nt == 2 && !strcmp(cmd, "PARK")) {
        int s = parse_slot(tok[1]);
        if (s == 0) {
            reply(c->fd, "400 BAD_REQUEST");
        } else if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else if (c->slot) {
            reply(c->fd, "409 CONFLICT ALREADY_PARKED");
        } else if (owner[s] >= 0) {
            reply(c->fd, "409 CONFLICT SLOT_OCCUPIED");
        } else {
            owner[s] = c->user;
            c->slot = s;
            snprintf(out, sizeof out, "200 OK %d", s);
            reply(c->fd, out);
        }
    } else if (nt == 2 && !strcmp(cmd, "LEAVE")) {
        int s = parse_slot(tok[1]);
        if (s == 0) {
            reply(c->fd, "400 BAD_REQUEST");
        } else if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else if (owner[s] < 0) {
            reply(c->fd, "409 CONFLICT SLOT_FREE");
        } else if (owner[s] != c->user) {
            reply(c->fd, "409 CONFLICT NOT_YOUR_SLOT");
        } else {
            owner[s] = -1;
            c->slot = 0;
            snprintf(out, sizeof out, "200 OK %d", s);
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
    release(c);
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
    for (int s = 0; s <= NSLOTS; s++) owner[s] = -1;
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
                reply(fd, "500 SERVER_ERROR SERVER_BUSY");
                close(fd);
            } else if (fd >= 0) {
                for (int i = 0; i < MAX_FD_CLIENTS; i++)
                    if (cl[i].fd < 0) {
                        cl[i].fd = fd;
                        cl[i].len = 0;
                        cl[i].user = -1;
                        cl[i].slot = 0;
                        nclients++;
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
            if (c->len == BUF_SIZE - 1) c->len = 0;
        }
    }
}
