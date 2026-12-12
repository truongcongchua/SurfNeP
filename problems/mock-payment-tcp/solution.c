// Lời giải mẫu: select() + bộ đệm dòng riêng mỗi client. Đơn hàng dùng chung mọi kết nối và còn sau khi client rời đi;
// tài khoản đăng nhập là của từng kết nối. Một luồng duy nhất nên mọi thao tác trên đơn tự nhiên là nguyên tử.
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
#define MAX_ORDERS 10000
#define NUSERS 32
#define BANK NUSERS  // chỉ số tài khoản của cổng thanh toán

typedef enum { PENDING, PAID, FAILED, CANCELLED } State;
static const char *STATE_NAME[] = { "PENDING", "PAID", "FAILED", "CANCELLED" };

typedef struct {
    int owner;
    long amount;
    State state;
} Order;

typedef struct {
    int fd;
    int user;  // 0..31 khách, 32 bank, -1 chưa đăng nhập
    char buf[BUF_SIZE];
    size_t len;
} Client;

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static int online[NUSERS + 1];
static Order orders[MAX_ORDERS];
static int norders;

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

// "user01".."user32" -> 0..31, "bank" -> 32, sai -> -1
static int find_account(const char *s) {
    if (strcmp(s, "bank") == 0) return BANK;
    if (strlen(s) != 6 || strncmp(s, "user", 4) != 0) return -1;
    if (s[4] < '0' || s[4] > '9' || s[5] < '0' || s[5] > '9') return -1;
    int n = (s[4] - '0') * 10 + (s[5] - '0');
    return (n >= 1 && n <= NUSERS) ? n - 1 : -1;
}

// 1-9 chữ số, giá trị >= 1; không hợp lệ -> 0
static long parse_amount(const char *s) {
    size_t len = strlen(s);
    if (len < 1 || len > 9) return 0;
    long v = 0;
    for (size_t i = 0; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

// "ORD" + đúng 4 chữ số -> 0..9999; sai cú pháp -> -1
static int parse_code(const char *s) {
    if (strlen(s) != 7 || strncmp(s, "ORD", 3) != 0) return -1;
    int v = 0;
    for (int i = 3; i < 7; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

static void release(Client *c) {
    if (c->user >= 0) online[c->user] = 0;
    c->user = -1;
}

// Trả về 0 nếu phải đóng client (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char *tok[6], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 6; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    char out[512];

    if (nt == 3 && !strcmp(cmd, "LOGIN")) {
        int u = find_account(tok[1]);
        if (u < 0 || strcmp(tok[2], u == BANK ? "bank123" : "123456") != 0) {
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
        return 1;
    }
    if (nt == 1 && !strcmp(cmd, "QUIT")) {
        reply(c->fd, "200 OK");
        return 0;
    }

    // 400: cú pháp
    int kind;  // 1 ORDER, 2 STATUS, 3 LIST, 4 CANCEL, 5 CONFIRM
    if (nt == 2 && !strcmp(cmd, "ORDER") && parse_amount(tok[1])) kind = 1;
    else if (nt == 2 && !strcmp(cmd, "STATUS") && parse_code(tok[1]) >= 0) kind = 2;
    else if (nt == 1 && !strcmp(cmd, "LIST")) kind = 3;
    else if (nt == 2 && !strcmp(cmd, "CANCEL") && parse_code(tok[1]) >= 0) kind = 4;
    else if (nt == 4 && !strcmp(cmd, "CONFIRM") && parse_code(tok[1]) >= 0 && parse_amount(tok[2]) &&
             (!strcmp(tok[3], "SUCCESS") || !strcmp(tok[3], "FAIL"))) kind = 5;
    else {
        reply(c->fd, "400 BAD_REQUEST");
        return 1;
    }
    // 401
    if (c->user < 0) {
        reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        return 1;
    }
    int bank = c->user == BANK;
    if ((kind == 5 && !bank) || ((kind == 1 || kind == 3 || kind == 4) && bank)) {
        reply(c->fd, "401 UNAUTHORIZED FORBIDDEN");
        return 1;
    }

    if (kind == 1) {
        if (norders >= MAX_ORDERS - 1) {
            reply(c->fd, "500 SERVER_ERROR");
            return 1;
        }
        Order *o = &orders[norders++];
        o->owner = c->user;
        o->amount = parse_amount(tok[1]);
        o->state = PENDING;
        snprintf(out, sizeof out, "200 OK ORD%04d", norders);
        reply(c->fd, out);
        return 1;
    }
    if (kind == 3) {
        int first = 1;
        // tối đa 9999 đơn x 14 byte: cần bộ đệm lớn hơn `out`
        static char big[10000 * 16];
        int len = snprintf(big, sizeof big, "200 OK ");
        for (int i = 0; i < norders; i++) {
            if (orders[i].owner != c->user) continue;
            len += snprintf(big + len, sizeof big - len, "%sORD%04d:%s", first ? "" : ",", i + 1, STATE_NAME[orders[i].state]);
            first = 0;
        }
        if (first) snprintf(big + len, sizeof big - len, "NONE");
        reply(c->fd, big);
        return 1;
    }

    int k = parse_code(tok[1]);
    if (k < 1 || k > norders) {
        reply(c->fd, "409 CONFLICT ORDER_NOT_FOUND");
        return 1;
    }
    Order *o = &orders[k - 1];
    if (kind == 2) {
        if (!bank && o->owner != c->user) reply(c->fd, "409 CONFLICT NOT_YOUR_ORDER");
        else {
            snprintf(out, sizeof out, "200 OK ORD%04d %s %ld", k, STATE_NAME[o->state], o->amount);
            reply(c->fd, out);
        }
    } else if (kind == 4) {
        if (o->owner != c->user) reply(c->fd, "409 CONFLICT NOT_YOUR_ORDER");
        else if (o->state != PENDING) reply(c->fd, "409 CONFLICT ALREADY_FINAL");
        else {
            o->state = CANCELLED;
            snprintf(out, sizeof out, "200 OK ORD%04d CANCELLED", k);
            reply(c->fd, out);
        }
    } else {
        State result = strcmp(tok[3], "SUCCESS") == 0 ? PAID : FAILED;
        if (parse_amount(tok[2]) != o->amount) {
            reply(c->fd, "409 CONFLICT AMOUNT_MISMATCH");
        } else if (o->state == PENDING) {
            o->state = result;
            snprintf(out, sizeof out, "200 OK ORD%04d %s", k, STATE_NAME[result]);
            reply(c->fd, out);
        } else if (o->state == result) {
            snprintf(out, sizeof out, "200 OK ORD%04d %s ALREADY", k, STATE_NAME[result]);
            reply(c->fd, out);
        } else {
            reply(c->fd, "409 CONFLICT ALREADY_FINAL");
        }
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
