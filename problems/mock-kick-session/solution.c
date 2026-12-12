// Lời giải mẫu: select() + bộ đệm dòng riêng mỗi client. Mỗi tài khoản có đúng một phiên: owner[u] trỏ tới client đang giữ nó.
// Đăng nhập nơi mới -> gửi "409 CONFLICT KICKED" cho client cũ rồi đóng nó (không đụng tới owner[u], vì nó đã thuộc về client mới).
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
#define NUSERS 32
#define MAX_TEXT 200

typedef struct {
    int fd;
    int user;  // 0..31: đã đăng nhập, -1: chưa
    char buf[BUF_SIZE];
    size_t len;
} Client;

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static Client *owner[NUSERS];  // client đang giữ phiên của từng tài khoản

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int find_user(const char *s) {
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return -1;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return -1;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return (n >= 1 && n <= NUSERS) ? n - 1 : -1;
}

// Gỡ phiên của client c (nếu c vẫn là chủ phiên).
static void release(Client *c) {
    if (c->user >= 0 && owner[c->user] == c) owner[c->user] = NULL;
    c->user = -1;
}

static void drop(Client *c) {
    release(c);
    close(c->fd);
    c->fd = -1;
    nclients--;
}

// Trả về 0 nếu phải đóng client (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char out[1024];

    // SAY: phần còn lại của dòng sau "SAY " là nội dung, đúng nguyên văn (kể cả dấu cách).
    if (strncmp(line, "SAY ", 4) == 0 || strcmp(line, "SAY") == 0) {
        const char *text = n >= 4 ? line + 4 : "";
        if (text[0] == 0 || strlen(text) > MAX_TEXT) {
            reply(c->fd, "400 BAD_REQUEST");
        } else if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else {
            int recipients = 0;
            for (int i = 0; i < MAX_FD_CLIENTS; i++) {
                Client *o = &cl[i];
                if (o->fd < 0 || o == c || o->user < 0) continue;
                snprintf(out, sizeof out, "200 OK MSG user%02d %s", c->user + 1, text);
                reply(o->fd, out);
                recipients++;
            }
            snprintf(out, sizeof out, "200 OK %d", recipients);
            reply(c->fd, out);
        }
        return 1;
    }

    char *tok[6], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 6; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";

    if (nt == 3 && !strcmp(cmd, "LOGIN")) {
        int u = find_user(tok[1]);
        if (u < 0 || strcmp(tok[2], "123456") != 0) {
            reply(c->fd, "401 UNAUTHORIZED BAD_CREDENTIALS");
        } else if (c->user >= 0) {
            reply(c->fd, "409 CONFLICT ALREADY_LOGGED_IN");
        } else {
            Client *old = owner[u];
            if (old != NULL) {
                reply(old->fd, "409 CONFLICT KICKED");
                old->user = -1;  // để drop() không gỡ phiên của client mới
                drop(old);
            }
            owner[u] = c;
            c->user = u;
            reply(c->fd, "200 OK");
        }
    } else if (nt == 1 && !strcmp(cmd, "WHOAMI")) {
        if (c->user < 0) {
            reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        } else {
            snprintf(out, sizeof out, "200 OK user%02d", c->user + 1);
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
                reply(fd, "500 SERVER_ERROR SERVER_BUSY");
                close(fd);
            } else if (fd >= 0) {
                for (int i = 0; i < MAX_FD_CLIENTS; i++)
                    if (cl[i].fd < 0) {
                        cl[i].fd = fd;
                        cl[i].len = 0;
                        cl[i].user = -1;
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
