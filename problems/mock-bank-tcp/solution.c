// Lời giải mẫu: select() + bộ đệm dòng riêng mỗi client; số dư và lịch sử theo tài khoản, dùng chung mọi kết nối.
// Một luồng duy nhất nên mỗi lệnh TRANSFER tự nhiên là nguyên tử (bản đa luồng phải khoá cả hai tài khoản).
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
#define NACC 5
#define HMAX 10

typedef struct {
    int fd;
    int acc;  // chỉ số tài khoản đã đăng nhập, -1: chưa
    char buf[BUF_SIZE];
    size_t len;
} Client;

typedef struct {
    const char *no, *pin;
    long balance;
    char hist[HMAX][48];  // vòng tròn: hist[(head - 1 - i) % HMAX] là giao dịch mới thứ i
    int head, count;
} Account;

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static Account acc[NACC] = {
    {"1001", "1111", 5000000}, {"1002", "2222", 3000000}, {"1003", "3333", 1000000},
    {"1004", "4444", 0},       {"1005", "5555", 200000},
};

static void reply(int fd, const char *s) {
    send(fd, s, strlen(s), 0);
    send(fd, "\n", 1, 0);
}

static int find_acc(const char *no) {
    for (int i = 0; i < NACC; i++)
        if (strcmp(no, acc[i].no) == 0) return i;
    return -1;
}

// 1-9 chữ số, giá trị >= 1; trả về 0 nếu không hợp lệ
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

static void add_hist(Account *a, const char *dir, const char *other, long amount) {
    snprintf(a->hist[a->head], sizeof a->hist[0], "%s|%s|%ld", dir, other, amount);
    a->head = (a->head + 1) % HMAX;
    if (a->count < HMAX) a->count++;
}

// Trả về 0 nếu phải đóng client (QUIT).
static int handle(Client *c, char *line) {
    size_t n = strlen(line);
    if (n && line[n - 1] == '\r') line[--n] = 0;
    char *tok[4], *save = NULL;
    int nt = 0;
    for (char *t = strtok_r(line, " ", &save); t && nt < 4; t = strtok_r(NULL, " ", &save)) tok[nt++] = t;
    const char *cmd = nt ? tok[0] : "";
    char out[1024];

    if (nt == 3 && !strcmp(cmd, "LOGIN")) {
        int i = find_acc(tok[1]);
        if (i >= 0 && !strcmp(acc[i].pin, tok[2])) {
            c->acc = i;
            reply(c->fd, "200 OK");
        } else {
            reply(c->fd, "403 INVALID_ACCOUNT");
        }
    } else if (nt == 1 && !strcmp(cmd, "BALANCE")) {
        if (c->acc < 0) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else {
            snprintf(out, sizeof out, "200 OK %ld", acc[c->acc].balance);
            reply(c->fd, out);
        }
    } else if (nt == 3 && !strcmp(cmd, "TRANSFER")) {
        long amount = parse_amount(tok[2]);
        int to = find_acc(tok[1]);
        if (amount == 0) {
            reply(c->fd, "400 BAD_REQUEST");
        } else if (c->acc < 0) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else if (to < 0) {
            reply(c->fd, "404 ACCOUNT_NOT_FOUND");
        } else if (to == c->acc) {
            reply(c->fd, "409 SAME_ACCOUNT");
        } else if (amount > acc[c->acc].balance) {
            reply(c->fd, "409 INSUFFICIENT_FUNDS");
        } else {
            Account *from = &acc[c->acc], *dst = &acc[to];
            from->balance -= amount;
            dst->balance += amount;
            add_hist(from, "OUT", dst->no, amount);
            add_hist(dst, "IN", from->no, amount);
            snprintf(out, sizeof out, "200 OK %ld", from->balance);
            reply(c->fd, out);
        }
    } else if (nt == 1 && !strcmp(cmd, "HISTORY")) {
        if (c->acc < 0) {
            reply(c->fd, "401 NOT_LOGGED_IN");
        } else {
            Account *a = &acc[c->acc];
            int len = snprintf(out, sizeof out, "200 OK %d", a->count);
            for (int i = 0; i < a->count; i++) {
                int k = (a->head - 1 - i + HMAX) % HMAX;  // mới nhất trước
                len += snprintf(out + len, sizeof out - len, "\n%s", a->hist[k]);
            }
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
                        cl[i].acc = -1;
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
            if (c->len == BUF_SIZE - 1) c->len = 0;
        }
    }
}
