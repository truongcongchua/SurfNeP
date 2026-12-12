// Lời giải mẫu: select() + bộ đệm dòng riêng mỗi client; các lượt giữ ghế dùng chung mọi kết nối.
// Hết hạn tính theo đồng hồ thật (clock_gettime) và được xử lý "lười": trước MỖI lệnh, các lượt giữ HELD có hạn <= bây giờ chuyển EXPIRED.
// Một luồng duy nhất nên "kiểm tra ghế trống rồi giữ" tự nhiên là nguyên tử (bản pthread phải khoá mutex).
#include <arpa/inet.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define MAX_CLIENTS 32
#define MAX_FD_CLIENTS 64
#define BUF_SIZE 4096
#define MAX_HOLDS 20000
#define MAX_SEATS 4
#define NUSERS 32

typedef enum { HELD, PAID, EXPIRED, REMOVED } State;
static const char *STATE_NAME[] = { "HELD", "PAID", "EXPIRED", "" };

typedef struct {
    int user;  // 0..31
    int flight;
    int nseats;
    int seat[MAX_SEATS];
    State state;
    long long expire_ms;
} Hold;

typedef struct {
    int fd;
    int user;  // 0..31: đã đăng nhập, -1: chưa
    char buf[BUF_SIZE];
    size_t len;
} Client;

static const char *FLIGHT_NAME[] = { "VN101", "VJ202" };
static const char *SEAT_NAME[2][9] = {
    { "1A", "1B", "1C", "2A", "2B", "2C", "3A", "3B", "3C" },
    { "1A", "1B", "2A", "2B" },
};
static const int SEAT_COUNT[2] = { 9, 4 };

static Client cl[MAX_FD_CLIENTS];
static int nclients;
static int online[NUSERS];
static Hold holds[MAX_HOLDS];
static int nholds;  // mã H<k> ứng với holds[k - 1]
static long long hold_ms;

static long long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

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

static int find_flight(const char *s) {
    for (int i = 0; i < 2; i++)
        if (strcmp(s, FLIGHT_NAME[i]) == 0) return i;
    return -1;
}

static int find_seat(int flight, const char *s) {
    for (int i = 0; i < SEAT_COUNT[flight]; i++)
        if (strcmp(s, SEAT_NAME[flight][i]) == 0) return i;
    return -1;
}

// 'H' + 1-5 chữ số, không bắt đầu bằng 0 -> số; sai -> 0
static int parse_hold_id(const char *s) {
    size_t len = strlen(s);
    if (len < 2 || len > 6 || s[0] != 'H' || s[1] == '0') return 0;
    int v = 0;
    for (size_t i = 1; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return 0;
        v = v * 10 + (s[i] - '0');
    }
    return v;
}

// "1A,2B" -> số ghế (1..4) và tên; sai cú pháp (rỗng, quá 4, trùng, sai dạng) -> 0
static int parse_seat_list(char *s, char *names[MAX_SEATS]) {
    int n = 0;
    char *p = s;
    for (;;) {
        char *comma = strchr(p, ',');
        if (comma) *comma = 0;
        if (n == MAX_SEATS) return 0;
        if (strlen(p) != 2 || p[0] < '1' || p[0] > '9' || p[1] < 'A' || p[1] > 'Z') return 0;
        for (int i = 0; i < n; i++)
            if (strcmp(names[i], p) == 0) return 0;
        names[n++] = p;
        if (!comma) break;
        p = comma + 1;
    }
    return n;
}

static int seat_taken(int flight, int seat) {
    for (int i = 0; i < nholds; i++) {
        Hold *h = &holds[i];
        if (h->flight != flight || (h->state != HELD && h->state != PAID)) continue;
        for (int k = 0; k < h->nseats; k++)
            if (h->seat[k] == seat) return 1;
    }
    return 0;
}

static void sweep(void) {
    long long now = now_ms();
    for (int i = 0; i < nholds; i++)
        if (holds[i].state == HELD && holds[i].expire_ms <= now) holds[i].state = EXPIRED;
}

// Client rời đi: tài khoản được trả, các lượt giữ chưa thanh toán của họ biến mất.
static void release(Client *c) {
    sweep();  // lượt đã quá hạn là EXPIRED (ở lại), không phải HELD (biến mất)
    if (c->user >= 0) {
        online[c->user] = 0;
        for (int i = 0; i < nholds; i++)
            if (holds[i].user == c->user && holds[i].state == HELD) holds[i].state = REMOVED;
    }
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
    sweep();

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
        return 1;
    }
    if (nt == 1 && !strcmp(cmd, "QUIT")) {
        reply(c->fd, "200 OK");
        return 0;
    }

    char *names[MAX_SEATS];
    int nseat = 0;
    int kind;  // 1 SEATS, 2 HOLD, 3 PAY, 4 RELEASE, 5 MYHOLDS
    if (nt == 2 && !strcmp(cmd, "SEATS")) kind = 1;
    else if (nt == 3 && !strcmp(cmd, "HOLD") && (nseat = parse_seat_list(tok[2], names)) > 0) kind = 2;
    else if (nt == 2 && !strcmp(cmd, "PAY") && parse_hold_id(tok[1])) kind = 3;
    else if (nt == 2 && !strcmp(cmd, "RELEASE") && parse_hold_id(tok[1])) kind = 4;
    else if (nt == 1 && !strcmp(cmd, "MYHOLDS")) kind = 5;
    else {
        reply(c->fd, "400 BAD_REQUEST");
        return 1;
    }
    if (c->user < 0) {
        reply(c->fd, "401 UNAUTHORIZED NOT_LOGGED_IN");
        return 1;
    }

    if (kind == 1) {
        int f = find_flight(tok[1]);
        if (f < 0) {
            reply(c->fd, "409 CONFLICT FLIGHT_NOT_FOUND");
            return 1;
        }
        int len = snprintf(out, sizeof out, "200 OK ");
        int first = 1;
        for (int s = 0; s < SEAT_COUNT[f]; s++) {
            if (seat_taken(f, s)) continue;
            len += snprintf(out + len, sizeof out - len, "%s%s", first ? "" : ",", SEAT_NAME[f][s]);
            first = 0;
        }
        if (first) snprintf(out + len, sizeof out - len, "NONE");
        reply(c->fd, out);
    } else if (kind == 5) {
        static char big[MAX_HOLDS * 16 + 64];  // mỗi mục tối đa "H20000:EXPIRED," = 15 byte
        int len = snprintf(big, sizeof big, "200 OK ");
        int first = 1;
        for (int i = 0; i < nholds; i++) {
            if (holds[i].user != c->user || holds[i].state == REMOVED) continue;
            len += snprintf(big + len, sizeof big - len, "%sH%d:%s", first ? "" : ",", i + 1, STATE_NAME[holds[i].state]);
            first = 0;
        }
        if (first) snprintf(big + len, sizeof big - len, "NONE");
        reply(c->fd, big);
    } else if (kind == 2) {
        int f = find_flight(tok[1]);
        if (f < 0) {
            reply(c->fd, "409 CONFLICT FLIGHT_NOT_FOUND");
            return 1;
        }
        int idx[MAX_SEATS];
        for (int i = 0; i < nseat; i++) {
            idx[i] = find_seat(f, names[i]);
            if (idx[i] < 0) {
                reply(c->fd, "409 CONFLICT SEAT_NOT_FOUND");
                return 1;
            }
        }
        int pending = 0;
        for (int i = 0; i < nholds; i++)
            if (holds[i].user == c->user && holds[i].state == HELD) pending++;
        if (pending >= 2) {
            reply(c->fd, "409 CONFLICT TOO_MANY_HOLDS");
            return 1;
        }
        for (int i = 0; i < nseat; i++) {
            if (seat_taken(f, idx[i])) {
                reply(c->fd, "409 CONFLICT SEAT_UNAVAILABLE");
                return 1;
            }
        }
        if (nholds >= MAX_HOLDS) {
            reply(c->fd, "500 SERVER_ERROR");
            return 1;
        }
        Hold *h = &holds[nholds++];
        h->user = c->user;
        h->flight = f;
        h->nseats = nseat;
        for (int i = 0; i < nseat; i++) h->seat[i] = idx[i];
        h->state = HELD;
        h->expire_ms = now_ms() + hold_ms;
        snprintf(out, sizeof out, "200 OK H%d", nholds);
        reply(c->fd, out);
    } else {
        int id = parse_hold_id(tok[1]);
        if (id > nholds || holds[id - 1].user != c->user || holds[id - 1].state == REMOVED) {
            reply(c->fd, "409 CONFLICT HOLD_NOT_FOUND");
            return 1;
        }
        Hold *h = &holds[id - 1];
        if (h->state == PAID) {
            reply(c->fd, "409 CONFLICT ALREADY_PAID");
        } else if (h->state == EXPIRED) {
            reply(c->fd, "409 CONFLICT HOLD_EXPIRED");
        } else if (kind == 3) {
            h->state = PAID;
            snprintf(out, sizeof out, "200 OK H%d PAID", id);
            reply(c->fd, out);
        } else {
            h->state = REMOVED;
            snprintf(out, sizeof out, "200 OK H%d", id);
            reply(c->fd, out);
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
    if (argc != 3) {
        fprintf(stderr, "usage: %s <port> <T>\n", argv[0]);
        return 1;
    }
    long t = atol(argv[2]);
    if (t < 1 || t > 3600) {
        fprintf(stderr, "T phai trong khoang 1..3600\n");
        return 1;
    }
    hold_ms = t * 1000LL;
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
